# Brasa e Faísca: watchfaces para Galaxy Watch e Wear OS

Duas watchfaces digitais esportivas em [Watch Face Format](https://developer.android.com/training/wearables/wff) (só XML e imagens, sem código rodando no relógio), com seis temas de cor e as ferramentas para criar outras.

**Brasa**

![Brasa em quatro modelos](previews/brasa-models.png)

**Faísca**

![Faísca em quatro modelos](previews/faisca-models.png)

Mais imagens, com todos os temas, a tela sempre ativa e os casos extremos: [Brasa](previews/brasa-sheet.png) e [Faísca](previews/faisca-sheet.png).

## Modelos de relógio

| `-Model` | Relógio | Precisa de | Situação |
| --- | --- | --- | --- |
| `ultra` | Galaxy Watch Ultra | Wear OS 6 | Usado no relógio |
| `watch6classic` | Galaxy Watch6 Classic, 43 e 47 mm | Wear OS 6 | Compila e valida; falta testar no relógio |
| `watch6` | Galaxy Watch6, 40 e 44 mm | Wear OS 6 | Compila e valida; falta testar no relógio |
| `generic` | Outro relógio redondo | Wear OS 5.1 | Compila e valida; falta testar no relógio |

O desenho usa uma tela de 480×480 e o relógio o ajusta ao tamanho real. O que muda entre os modelos é o nome escrito no mostrador e a versão mínima do sistema. Se o seu Watch6 ainda estiver no Wear OS 5.1, use `generic`.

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

Troque `brasa` por `faisca` e o modelo pelo seu. Sem `-Install`, o script só valida, compila e mede a memória.

No relógio, segure o dedo na watchface atual, escolha a nova e toque em **Personalizar** para trocar o tema. Se os dados não aparecerem, confira as permissões da watchface e se o Samsung Health e o Samsung Weather estão configurados.

Quando terminar, **desligue a depuração sem fio**: ela gasta bastante bateria (ver [docs/bateria.md](docs/bateria.md)).

## Criar ou mudar uma watchface

Veja [docs/desenvolvimento.md](docs/desenvolvimento.md): como mudar cores, acrescentar um modelo de relógio e começar uma face nova.

## Bateria

No teste feito, as duas ficaram empatadas com a face digital de fábrica, dentro da margem de erro. Pela luz emitida, deveriam gastar menos, mas a medição não confirmou isso. Números, método e ressalvas em [docs/bateria.md](docs/bateria.md).

## Limitações

- **Testadas só no Galaxy Watch Ultra.** Nos outros modelos falta conferir no relógio.
- **Só telas redondas**, com Wear OS 5.1 ou mais novo.
- **Sono e sensação térmica dependem de apps da Samsung** (Samsung Health e Samsung Weather). Em outras marcas, esses campos mostram `--`.
- **Textos fixos em português:** na Brasa, "SEG" e as iniciais dos dias da semana (D S T Q Q S S) não acompanham o idioma do relógio.
- **Anel de batimentos com faixa fixa,** de 45 a 190 bpm. É só um indicador visual, sem uso médico; mude os valores em `tools/brasa.xml` e `tools/faisca.xml`.
- **Fora das regras da Play Store:** a tela sempre ativa acende 71% dos pixels na Brasa e 36% na Faísca, e o limite é 15%.
- **Assinatura de debug:** serve só para uso pessoal. Um APK compilado em outro computador não atualiza o já instalado; desinstale antes.
- **Um modelo por vez:** os modelos da mesma face têm o mesmo ID, então instalar um substitui o outro.
- Os scripts foram testados só no Windows.

Projeto pessoal, sem vínculo com a Samsung ou o Google. Galaxy, Galaxy Watch e Wear OS são marcas de seus donos.
