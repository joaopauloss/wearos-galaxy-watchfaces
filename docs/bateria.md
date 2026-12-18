# Consumo de bateria

Resultados de **um relógio, em um teste curto**. Servem de referência, não de promessa: o gasto depende do modelo, do uso e dos ajustes de cada um.

- **Relógio:** Galaxy Watch Ultra (bateria de 590 mAh), no pulso, com a tela sempre ativa.
- **Comparação:** Brasa (tema Floresta), Faísca (tema Brasa) e o Painel digital, face de fábrica da Samsung.

## Conclusão

1. **Empate.** O teste não mostrou diferença confiável entre as três faces.
2. **A depuração sem fio inflou os números.** Boa parte do gasto veio do Wi-Fi acordando o relógio; no uso normal, espere bem menos.
3. **Brasa e Faísca emitem menos luz**, então em teoria gastam menos. A medição não confirmou isso.

O gasto com a tela ligada não foi medido, nem o da LCD.

## Teórico: luz emitida

Em telas OLED, o gasto da tela cresce com a luz emitida. A tabela traz a média de luz na área redonda, calculada em capturas do relógio; 100% seria a tela toda branca.

| Face | Tela ligada | Sempre ativa | Pixels acesos, sempre ativa |
| --- | --- | --- | --- |
| Brasa | 6,3% | 3,1% | 54% |
| Faísca | 7,6% | 4,5% | 34% |
| Painel digital | 13,2% | 8,1% | 24% |

- A Brasa acende mais pixels, mas quase todos muito escuros; por isso emite menos luz no total.
- Na Faísca, cerca de 80% da luz da tela sempre ativa vem dos números da hora.
- Estes pixels acesos vêm do relógio. Os 71% e 36% citados no README vêm das prévias geradas no computador, por isso diferem.
- As três faces mantêm a economia de energia da tela (*display offload*), conferida no log.

## Medido: tela sempre ativa

| Face | Gasto por hora | Erro padrão |
| --- | --- | --- |
| Painel digital | 10,7% | ± 0,4 |
| Brasa | 11,7% | ± 0,5 |
| Faísca | 11,9% | ± 0,4 |

Os valores são altos porque a depuração sem fio ficou ligada o tempo todo. São só 8 intervalos de leitura: uma diferença de até uns 2 pontos por hora poderia passar despercebida.

### Peso da depuração sem fio

| Situação | Gasto por hora |
| --- | --- |
| Tela apagada, sem tráfego de Wi-Fi | cerca de 1% |
| Tela quase sempre apagada, com tráfego | cerca de 8% |
| Tela sempre ativa, com tráfego (este teste) | cerca de 11% |

As situações não são idênticas, então a comparação é aproximada.

## Como foi medido

1. Relógio no pulso, conectado por adb sem fio. Fora do pulso a tela apaga por completo.
2. Três rodadas de 10 minutos por face, mudando a ordem a cada rodada.
3. Leitura do contador de carga e do estado da tela a cada 20 segundos.
4. O contador só atualiza a cada 10 minutos, então cada intervalo misturou duas faces. O gasto de cada uma saiu por mínimos quadrados, conforme os minutos de cada face no intervalo.

## Como medir no seu relógio

Sem conexão durante o teste, porque o relógio registra a carga sozinho:

1. Carregue o relógio e desligue a depuração sem fio.
2. Use cada face por cerca de 3 horas no pulso, em uso parecido, e anote a hora de cada troca.
3. Antes de recarregar, ligue a depuração e salve o histórico:

   ```sh
   adb shell dumpsys -t 100 batterystats --history
   ```

4. Para cada face, divida a queda de `charge` pela carga que equivale a 1% da bateria e pelo número de horas. No relógio testado, 1% equivale a cerca de 2,84 unidades de `charge`; em outro modelo, calcule comparando `charge` com o nível da bateria.

O histórico registra a atividade do relógio e pode conter dados pessoais. Não o publique sem revisar.

## O que não ajudou

Esconder a bateria na tela sempre ativa da Brasa não reduziu os redesenhos. O relógio redesenha a face a quase todo aviso de bateria do sistema, com ou sem ela visível.
