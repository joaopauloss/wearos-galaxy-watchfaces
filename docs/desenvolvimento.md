# Desenvolvimento

## Onde fica cada coisa

| Caminho | O que é |
| --- | --- |
| `tools/brasa.xml`, `tools/faisca.xml` | Layouts da Brasa e da Faísca. **São estes que se editam.** |
| `lcd/src/main/res/raw/watchface.xml` | Layout da LCD, editado à mão |
| `tools/brasaart.py`, `tools/faiscaart.py` | Geram a fonte, a arte e o `watchface.xml` de cada face |
| `tools/lcdfont.py` | Gera as duas fontes de segmentos da LCD |
| `tools/art/lcd/*.svg` | Visor e linha da LCD, feitos à mão |
| `tools/devices.json` | Modelos de relógio |
| `tools/icons/*.svg` | Ícones, compartilhados pelas faces |
| `tools/preview.py` | Transforma os SVGs em PNG e desenha as prévias, sem relógio nem emulador |
| `tools/fontlib.py` | Monta arquivos TTF a partir de polígonos |
| `<face>/src/main/res` | O que vai para todos os modelos |
| `<face>/src/<modelo>/res` | O que muda em cada modelo: mostrador e miniatura |
| `build.gradle.kts` | Configuração comum a todas as faces |

Não edite o que é gerado: o `watchface.xml` da Brasa e da Faísca, os PNGs, as fontes e os SVGs em `tools/art/brasa` e `tools/art/faisca` (estes nem entram no git).

## Preparar

Além do que a [instalação](../README.md#1-preparar-o-computador) pede, é preciso Python 3.11 ou mais novo, o Edge ou o Chrome, e o Pillow:

```powershell
python -m pip install pillow
```

## Ciclo de trabalho

Rode a partir da pasta do projeto. Para a Faísca, troque `brasa` por `faisca`. Na LCD, o primeiro comando é `python tools\lcdfont.py`, e só é preciso se você mudar as fontes.

```powershell
python tools\brasaart.py
python tools\preview.py brasa
powershell -ExecutionPolicy Bypass -File .\build.ps1 -Face brasa -Model ultra
```

As imagens ficam em `previews\`. A folha de prévias inclui todos os temas, textos longos e dados ausentes. Na Faísca, os valores usam a fonte do sistema do relógio; a prévia usa outra, então a largura difere um pouco.

## Acrescentar um modelo de relógio

1. Acrescente uma linha em `tools/devices.json`:

   ```json
   "watch8": {"name": "Galaxy Watch8", "brand": "GALAXY", "label": "WATCH8", "wff": 4}
   ```

   - `brand` vai na borda e `label` no mostrador, em maiúsculas. Vazios, somem.
   - `wff` é a versão do formato: 3 para Wear OS 5.1, 4 para Wear OS 6. As faces atuais precisam de 3 ou mais, por causa do `isAutoSize`.
2. Rode os geradores e a prévia da Brasa e da Faísca. A LCD não muda conforme o modelo.
3. Compile com `-Model watch8`.

O modelo também aparece como variante no Gradle, sem mexer em mais nada. Para mudar outra parte do desenho conforme o relógio, use o `device` que a função `dial()` de cada gerador recebe.

## Criar uma watchface nova

1. Crie a pasta `<nova>` com um `build.gradle.kts` igual ao de `brasa/`. O ID do app sai do nome da pasta (`watchfaces.<nova>`), então use só letras minúsculas e números.
2. Copie de `brasa/src/main` o `AndroidManifest.xml`, `res/xml` e `res/values*`, e ajuste os nomes.
3. Escreva `res/raw/watchface.xml`. Pode ser à mão, sem gerador, com os SVGs em `tools/art/<nova>/`: a `lcd` é um exemplo.
4. Rode `preview.py <nova>` e o `build.ps1 -Face <nova>`.

O Gradle encontra a pasta sozinho. Para ter temas de cor, o caminho mais curto é copiar `faiscaart.py`, que já reaproveita os temas e a fonte da Brasa. Um elemento do formato que a prévia não conhece gera erro; acrescente-o em `Renderer.node`.

## Temas

As cores ficam em `THEMES`, no `tools/brasaart.py`, e valem para a Brasa e a Faísca. Para criar outro tema, acrescente-o ali e ponha o nome `theme_<id>` nos arquivos `strings.xml` das duas (`values` e `values-en`).

Na LCD, cada tema é uma `ColorOption` no próprio `watchface.xml`, com as cinco cores explicadas no começo do arquivo.

Nos modelos XML:

- `<Themed>` repete o conteúdo para cada tema e mostra só o escolhido;
- `<EachTheme>` só repete;
- `<Gauge>` (Faísca) vira as formas escuras que cobrem a parte apagada de um medidor.

## De onde vêm os dados

| Dado | Origem | Brasa | Faísca | LCD |
| --- | --- | --- | --- | --- |
| Hora, data, bateria, batimentos | Watch Face Format | Sim | Sim | Sim |
| Passos | Watch Face Format | Sim | Não | Não |
| Temperatura e chance de chuva | Watch Face Format (`WEATHER.*`) | Sim | Sim | Sim |
| Sensação térmica | Complicação do Samsung Weather | Sim | Não | Sim |
| Sono | Complicação do Samsung Health | Sim | Sim | Sim |
| Estresse | Complicação do Samsung Health, só o atalho | Não | Não | Sim |

## Armadilhas

- **Tela preta com o XML válido.** O validador aceita nomes de dados que o relógio não conhece, como `WEATHER.TEMPERATURE_LOW` (o certo é `WEATHER.DAY_TEMPERATURE_LOW`). Procure `is invalid` no `adb logcat`.
- **Fonte de complicação que não muda.** O relógio guarda a fonte de cada `slotId`. Ao trocar a fonte, use um id novo.
- **Economia de energia da tela sempre ativa** (*display offload*). Para o relógio mantê-la:
  - hora e minutos opacos no modo ambiente, um `TimeText` para cada;
  - nenhum outro elemento visível usando hora, minuto ou segundo (dia, semana e mês podem);
  - nada sobre os números: nesse modo, a hora é desenhada por cima de todo o resto.

  Para conferir, apague a tela e procure `onDisplayOffloadStateSuccess` no `adb logcat`.
