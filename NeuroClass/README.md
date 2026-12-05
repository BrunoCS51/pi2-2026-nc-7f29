# NeuroClass — distribuição demonstrativa

O NeuroClass é um protótipo acadêmico de apoio ao acompanhamento temporal de matrículas com indicação de evasão. Esta pasta contém uma distribuição autônoma para instalação local no Windows, com interface web, API, banco demonstrativo, modelo adaptativo e seis períodos tratados para simulação.

O score organiza prioridades relativas: não é probabilidade calibrada, diagnóstico nem decisão automática. A avaliação humana continua obrigatória.

## Requisitos

- Windows 10 ou 11;
- Python 3.11 ou superior disponível no `PATH`;
- conexão com a internet durante a instalação das dependências Python;
- navegador moderno, preferencialmente Google Chrome ou Microsoft Edge;
- porta local 8000 disponível.

Node.js não é necessário para executar esta distribuição.

## Instalação em uma única etapa

1. Baixe ou clone o repositório.
2. Abra a pasta `NeuroClass`.
3. Execute `INSTALAR_NEUROCLASS.bat`.
4. Aguarde a criação da `.venv`, a instalação das dependências, a extração dos seis períodos e a restauração da demonstração.

O instalador é idempotente: pode ser executado novamente para reparar dependências, reextrair os CSVs e restaurar o estado demonstrativo.

## Inicialização

Execute `INICIAR_NEUROCLASS.bat`. O sistema inicia em `http://127.0.0.1:8000` e tenta abrir o navegador automaticamente. Mantenha o terminal aberto durante o uso; pressione `Ctrl+C` para encerrar.

## Credenciais exclusivamente demonstrativas

| Perfil | E-mail | Senha |
|---|---|---|
| Administrador | `admin@neuroclass.local` | `NeuroClass!2026` |
| Acompanhamento | `acompanhamento@neuroclass.local` | `NeuroClass!2026` |
| Somente leitura | `leitura@neuroclass.local` | `NeuroClass!2026` |

Essas credenciais e o segredo local presente no executor são públicos e servem apenas à demonstração. Não utilize esta configuração em produção.

## Restauração

1. Encerre o NeuroClass com `Ctrl+C`.
2. Execute `RESTAURAR_DEMONSTRACAO.bat`.
3. Digite `RESTAURAR` quando solicitado.

A restauração substitui somente `runtime/demonstracao/atual` pelo estado inicial distribuído, no qual os períodos 01, 02 e 03 já foram processados e o período 04 é o próximo esperado.

## Simulação com os seis períodos

O arquivo `DATASET_PARA_SIMULACAO_NA_APRESENTACAO/periodos_01_06.zip` contém os períodos 01 a 06. O instalador os extrai na mesma pasta.

- Os períodos 01 a 03 compõem o estado inicial restaurável.
- Importe manualmente `periodo_04.csv`, depois `periodo_05.csv` e `periodo_06.csv`, sempre nessa ordem.
- Na página **Importação**, confirme o próximo período esperado e selecione o CSV correspondente.
- Cada importação valida o arquivo, avalia previsões anteriores, executa a decisão de retreinamento quando aplicável e gera as previsões do ciclo seguinte.
- Não reenvie um arquivo já concluído, salvo em procedimento de revisão autorizado.

Os CSVs já passaram pela consolidação, tratamento semântico, conversão numérica, organização temporal e seleção dos atributos exigidos pelo pacote institucional. A reprodução integral desse processamento não faz parte desta distribuição: exige a obtenção do OULAD bruto e a aplicação da metodologia documentada no projeto.

## Dados, modelo e metodologia

A distribuição preserva:

- pacote institucional `oulad-2026.12.03`;
- normalizador ajustado no treinamento inicial;
- MLP 13–21–1 e artefatos versionados;
- banco inicial com histórico dos três primeiros períodos;
- política temporal de avaliação, retreinamento e promoção/rejeição do candidato.

O runtime não depende do `Lab` nem de caminhos externos ao pacote. O arquivo de desenvolvimento que reconstruía o pacote a partir do Lab não integra esta distribuição.

## Origem e licença do OULAD

O OULAD foi produzido pela The Open University e é distribuído sob licença **CC BY 4.0**, que permite compartilhamento e adaptação mediante atribuição. Consulte `DATASET_PARA_SIMULACAO_NA_APRESENTACAO/LICENCA_E_ORIGEM_OULAD.md` para referências, links e indicação das transformações realizadas.

## Estrutura resumida

```text
NeuroClass/
├── Backend/                         API, banco e ciclo temporal
├── Frontend/                        interface web e identidade visual
├── Modulo_IA/                       motor e pacote institucional
├── DATASET_PARA_SIMULACAO_NA_APRESENTACAO/
│   ├── periodos_01_06.zip
│   └── LICENCA_E_ORIGEM_OULAD.md
├── runtime/demonstracao/estado_inicial/
├── INSTALAR_NEUROCLASS.bat
├── INICIAR_NEUROCLASS.bat
├── RESTAURAR_DEMONSTRACAO.bat
├── preparar_demonstracao.py
└── requirements.txt
```

## Limitações

- Protótipo acadêmico para execução local demonstrativa;
- SQLite e segredo demonstrativo não são configuração de produção;
- não há garantia de generalização para outras instituições;
- o score não é probabilidade calibrada;
- implantação real exige validação institucional, segurança, privacidade, governança e infraestrutura adequadas.

Repositório: https://github.com/BrunoCS51/pi2-2026-nc-7f29
