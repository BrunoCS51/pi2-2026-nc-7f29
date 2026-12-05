# NeuroClass

O **NeuroClass** é um protótipo acadêmico de apoio ao acompanhamento da evasão em disciplinas do ensino superior. O sistema utiliza uma rede neural perceptron multicamadas (MLP) e dados acadêmicos organizados temporalmente para classificar matrículas com ou sem indicação de evasão no período seguinte, apoiando a priorização do acompanhamento institucional.

O projeto foi desenvolvido para a disciplina de **Projetos Integrados II** do curso de **Inteligência Artificial e Ciência de Dados da Universidade de Uberaba (UNIUBE)**. Sua disponibilização atende às orientações acadêmicas da disciplina e tem finalidade exclusivamente acadêmica, educacional e demonstrativa.

## Autoria e orientação

- **Bruno Sousa de Castro** — RA 5132956
- **Dener Reis Menezes** — RA 5170343
- **Orientação acadêmica:** Florisvaldo Cardozo Bomfim Junior

## Finalidade

O NeuroClass foi concebido como ferramenta de apoio à decisão para equipes acadêmicas. O protótipo permite importar dados periódicos, executar inferências com um modelo institucional versionado, acompanhar matrículas sinalizadas e registrar intervenções realizadas.

No estudo de caso adotado, evasão significa a desistência de uma matrícula em uma disciplina, de acordo com o desfecho disponível no OULAD. Essa definição não equivale necessariamente ao abandono definitivo de um curso ou de uma instituição.

O score produzido pelo modelo é utilizado para ordenação de prioridades. Ele não representa uma probabilidade calibrada, não determina causalidade, não confirma isoladamente uma evasão e não substitui a avaliação humana.

## Principais funcionalidades

- autenticação com sessões expiráveis e perfis de acesso;
- isolamento institucional dos dados;
- importação sequencial e idempotente de arquivos CSV por período;
- validação de esquema, ordem temporal e integridade dos dados importados;
- geração de previsões binárias para o período seguinte;
- acompanhamento temporal das matrículas sinalizadas;
- filtros por período, classificação, disciplina, oferta e situação do acompanhamento;
- registro rastreável de atendimentos e da intenção de evasão identificada;
- avaliação das previsões anteriores quando os desfechos se tornam disponíveis;
- retreinamento adaptativo controlado, com promoção ou rejeição do modelo candidato;
- versionamento e preservação dos modelos anteriores;
- apresentação de métricas, matrizes de confusão e histórico dos ciclos;
- exportação autorizada de previsões e exclusão administrativa de estudantes;
- ambiente local de demonstração restaurável.

## Tecnologias

### Backend e inteligência artificial

- Python;
- FastAPI e Uvicorn;
- SQLAlchemy e SQLite;
- Pydantic;
- NumPy e pandas;
- implementação própria da MLP e do processo de retreinamento temporal.

### Interface e validação

- HTML, CSS e JavaScript;
- Pytest e HTTPX para testes automatizados;
- Playwright para testes funcionais da interface.

## Estrutura prevista para publicação

```text
TCC-Final/
├── README.md
├── Prototipo_2/            # aplicação, módulo de IA, testes e ambiente demonstrativo
├── [documentação técnica futura]
└── [manual do usuário futuro]
```

Somente o `Prototipo_2`, a futura documentação técnica, o futuro manual do usuário e este README geral estão previstos para publicação. Os dois documentos futuros ainda não fazem parte desta etapa.

## Instalação e execução local

### Requisitos

- Python com suporte às dependências listadas em `Prototipo_2/requirements.txt`;
- Node.js 18 ou superior apenas para executar os testes de interface;
- Microsoft Edge instalado para os testes Playwright atualmente configurados.

No Windows, a partir da raiz do repositório:

```powershell
cd Prototipo_2
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm install
```

Para preparar o ambiente local de demonstração, quando ainda não estiver disponível:

```powershell
.\.venv\Scripts\python.exe preparar_demonstracao.py prepare
```

Para iniciar o NeuroClass:

```powershell
.\INICIAR_NEUROCLASS.bat
```

Depois, acesse [http://127.0.0.1:8000](http://127.0.0.1:8000).

Para restaurar exclusivamente o estado inicial da demonstração, com os períodos 1 a 3 já processados e o período 4 disponível para importação manual:

```powershell
.\RESTAURAR_DEMONSTRACAO.bat
```

## Credenciais demonstrativas

As contas abaixo existem exclusivamente no ambiente local de demonstração. Todas utilizam a senha `NeuroClass!2026`:

| Perfil | E-mail |
|---|---|
| Administrador institucional | `admin@neuroclass.local` |
| Acompanhamento | `acompanhamento@neuroclass.local` |
| Somente leitura | `leitura@neuroclass.local` |

Essas credenciais e o segredo local de demonstração não devem ser utilizados em implantação real. Uma eventual implantação deverá configurar segredo próprio, novas credenciais, HTTPS e controles operacionais adequados.

## Testes

Na pasta `Prototipo_2`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm run test:ui
npm run test:acompanhamento
```

Os testes de interface exigem que a aplicação esteja disponível em `http://127.0.0.1:8765`, conforme a configuração dos executores de teste.

## Dataset OULAD

A demonstração utiliza dados anonimizados do **Open University Learning Analytics Dataset (OULAD)**, publicado pela **The Open University**, Reino Unido. O conjunto reúne informações demográficas, matrículas, avaliações, ofertas acadêmicas e interações com o ambiente virtual de aprendizagem, referentes a módulos apresentados em 2013 e 2014.

> Kuzilek, J.; Hlosta, M.; Zdrahal, Z. *Open University Learning Analytics dataset*. Scientific Data, 4, 170171 (2017). DOI: [10.1038/sdata.2017.171](https://doi.org/10.1038/sdata.2017.171).

- [Página oficial do OULAD](https://analyse.kmi.open.ac.uk/open_dataset)
- [Registro no UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset)

O OULAD é disponibilizado sob licença **Creative Commons Attribution 4.0 (CC BY 4.0)**. Sua utilização deve preservar a atribuição aos autores e respeitar os termos aplicáveis ao conjunto.

## Limitações conhecidas

- o protótipo foi validado com o pacote institucional do OULAD e não comprova generalização para outras instituições;
- o modelo utiliza dados históricos anonimizados de um contexto educacional específico;
- o score não é uma probabilidade calibrada;
- o OULAD não fornece a data de publicação das notas, o que limita sua utilização temporal prospectiva;
- atributos demográficos e socioeconômicos exigem avaliação de necessidade, equidade, privacidade e governança antes de qualquer uso institucional;
- não foi demonstrada relação causal entre os atendimentos registrados e a permanência acadêmica;
- SQLite e o ambiente atual são destinados à execução local e demonstrativa, não a operação concorrente em produção;
- uma adoção real exige validação com dados institucionais compatíveis, definição local do desfecho, controles de segurança, privacidade, governança e acompanhamento humano.

## Documentação

A documentação técnica definitiva e o manual do usuário serão produzidos em etapas posteriores e incorporados ao repositório quando concluídos e aprovados. Este README não os substitui.

## Finalidade acadêmica, direitos e uso

Este repositório apresenta um **protótipo acadêmico e educacional**, disponibilizado como resultado de atividade universitária. O software é fornecido no estado em que se encontra, sem garantias expressas ou implícitas de adequação, disponibilidade, precisão ou segurança para utilização em produção.

Os direitos autorais sobre o código, os textos, a identidade visual e os demais materiais originais são preservados por seus respectivos titulares. A disponibilização pública do repositório não concede automaticamente autorização para reutilização, modificação, redistribuição, sublicenciamento ou exploração comercial. Qualquer uso dessa natureza depende de autorização prévia dos titulares.

Bibliotecas, frameworks, datasets e demais componentes de terceiros permanecem sujeitos às suas próprias licenças e condições. A eventual autorização dos titulares do NeuroClass não substitui a obrigação de respeitar essas licenças, incluindo os termos de atribuição do OULAD.
