# Brasa, Faísca e LCD: watchfaces para Galaxy Watch e Wear OS

Três watchfaces digitais em [Watch Face Format](https://developer.android.com/training/wearables/wff) (só XML e imagens, sem código rodando no relógio), cada uma com seis temas de cor, e as ferramentas para criar outras.

**Brasa** (`brasa`): esportiva, com números em degradê.

![Brasa em quatro modelos](previews/brasa-models.png)

**Faísca** (`faisca`): esportiva, com a hora na horizontal.

![Faísca em quatro modelos](previews/faisca-models.png)

**LCD** (`lcd`): retrô, no estilo dos relógios digitais de visor LCD. Igual em todos os modelos. A folha mostra os temas, a tela sempre ativa e os casos extremos.

![LCD em seis temas](previews/lcd-sheet.png)

As mesmas folhas para as outras duas: [Brasa](previews/brasa-sheet.png) e [Faísca](previews/faisca-sheet.png).

## Modelos de relógio

| `-Model` | Relógio | Precisa de | Situação |
| --- | --- | --- | --- |
| `ultra` | Galaxy Watch Ultra | Wear OS 6 | Brasa e Faísca usadas no relógio; a LCD compila e valida |
| `watch6classic` | Galaxy Watch6 Classic, 43 e 47 mm | Wear OS 6 | Compila e valida; falta testar no relógio |
| `watch6` | Galaxy Watch6, 40 e 44 mm | Wear OS 6 | Compila e valida; falta testar no relógio |
| `generic` | Outro relógio redondo | Wear OS 5.1 | Compila e valida; falta testar no relógio |

O desenho usa uma tela de 480×480 e o relógio o ajusta ao tamanho real. O que muda entre os modelos é a versão mínima do sistema e, na Brasa e na Faísca, o nome escrito no mostrador. Se o seu Watch6 ainda estiver no Wear OS 5.1, use `generic`.

## Instalar

Não há APK pronto: compile e instale a partir do Windows.

### 1. Preparar o computador

1. Instale o **JDK 17** e aponte a variável `JAVA_HOME` para ele.
2. Instale o **Android SDK** (pelo Android Studio ou pelas [command-line tools](https://developer.android.com/studio#command-tools)) e aponte `ANDROID_HOME` para ele. São necessários:

   ```powershell
   sdkmanager "platform-tools" "platforms;android-36" "build-tools;36.0.0"
   ```

3. Na pasta do projeto, baixe os validadores do Google ([google/watchface](https://github.com/google/watchface)):

   ```powershell
   New-Item -ItemType Directory -Force .toolchain\wff
   Invoke-WebRequest https://github.com/google/watchface/releases/download/release/wff-validator.jar -OutFile .toolchain\wff\wff-validator.jar
   Invoke-WebRequest https://github.com/google/watchface/releases/download/release/memory-footprint.jar -OutFile .toolchain\wff\memory-footprint.jar
   ```

### 2. Conectar o relógio

1. No relógio, em Configurações > Sobre o relógio > Informações do software, toque várias vezes em **Versão do software** até ativar o modo desenvolvedor.
2. Em Opções do desenvolvedor, ligue a **Depuração ADB** e a **Depuração sem fio**. Relógio e computador precisam estar na mesma rede Wi-Fi.
3. Em Depuração sem fio, toque em **Parear novo dispositivo** e use o endereço e o código mostrados. Depois conecte com o endereço da tela anterior, que tem outra porta:

   ```powershell
   & "$env:ANDROID_HOME\platform-tools\adb.exe" pair ENDERECO:PORTA
   & "$env:ANDROID_HOME\platform-tools\adb.exe" connect ENDERECO:PORTA
   ```

Os nomes dos menus podem mudar um pouco conforme a versão.

### 3. Compilar e instalar

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Face brasa -Model watch6classic -Install
```

Troque `brasa` por `faisca` ou `lcd` e o modelo pelo seu. Sem `-Install`, o script só valida, compila e mede a memória.

No relógio, segure o dedo na watchface atual, escolha a nova e toque em **Personalizar** para trocar o tema. Se os dados não aparecerem, confira as permissões da watchface e se o Samsung Health e o Samsung Weather estão configurados.

Quando terminar, **desligue a depuração sem fio**: ela gasta bastante bateria (ver [docs/bateria.md](docs/bateria.md)).

## Criar ou mudar uma watchface

Veja [docs/desenvolvimento.md](docs/desenvolvimento.md): como mudar cores, acrescentar um modelo de relógio e começar uma face nova.

## Bateria

No teste feito, a Brasa e a Faísca ficaram empatadas com a face digital de fábrica, dentro da margem de erro. Pela luz emitida, deveriam gastar menos, mas a medição não confirmou isso. A LCD não foi medida. Números, método e ressalvas em [docs/bateria.md](docs/bateria.md).

## Limitações

- **Pouco testadas em relógios.** A Brasa e a Faísca foram usadas só no Galaxy Watch Ultra. A LCD e os outros modelos ainda precisam ser conferidos no relógio.
- **Só telas redondas**, com Wear OS 5.1 ou mais novo.
- **Sono, sensação térmica e estresse dependem de apps da Samsung** (Samsung Health e Samsung Weather). Em outras marcas, esses campos mostram `--`.
- **Estresse só como atalho:** o Samsung Health não envia o nível pela complicação, apenas o ícone. Por isso a LCD mostra "VER" e abre a tela de estresse.
- **Textos fixos em português:** os rótulos da LCD (TEMP, CHUVA, SONO...) e, na Brasa, "SEG" e as iniciais dos dias da semana (D S T Q Q S S) não acompanham o idioma do relógio.
- **Medidor de batimentos com faixa fixa** na Brasa e na Faísca, de 45 a 190 bpm. É só um indicador visual, sem uso médico; mude os valores em `tools/brasa.xml` e `tools/faisca.xml`.
- **Fora das regras da Play Store:** a tela sempre ativa acende 71% dos pixels na Brasa, 36% na Faísca e 23% na LCD, e o limite é 15%.
- **Assinatura de debug:** serve só para uso pessoal. Um APK compilado em outro computador não atualiza o já instalado; desinstale antes.
- **Um modelo por vez:** os modelos da mesma face têm o mesmo ID, então instalar um substitui o outro.
- Os scripts foram testados só no Windows.

"WATER RESIST", na LCD, é só decoração e não diz nada sobre a resistência do relógio à água.

## Licença

[MIT](LICENSE): pode usar, copiar e modificar, mantendo o aviso de licença.

Projeto pessoal, sem vínculo com a Samsung ou o Google. Galaxy, Galaxy Watch e Wear OS são marcas de seus donos.
