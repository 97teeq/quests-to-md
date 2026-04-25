# FTB Quests to Markdown Converter

Converte arquivos de quests do mod **FTB Quests** (formato `.snbt`) em arquivos **Markdown** organizados e otimizados para consumo por LLMs.

## Uso

```bash
python ftb_to_md.py
```

Por padrão, o script lê de:
```
C:\Users\win\AppData\Roaming\.minecraft\versions\d&d\config\ftbquests\quests
```

e grava os arquivos `.md` na pasta:
```
./quests_md/
```

### Parâmetros

| Parâmetro | Descrição |
|---|---|
| `-i`, `--input` | Caminho para a pasta raiz das quests FTB |
| `-o`, `--output` | Pasta de saída para os arquivos Markdown |

### Exemplo

```bash
python ftb_to_md.py -i "./minhas_quests" -o "./docs"
```

## Funcionalidades

- Parse nativo de arquivos `.snbt` (sem dependências externas)
- Conversão de códigos de cor do Minecraft para formatação Markdown
- Remoção de tags de imagem (`{image:...}`)
- Extração de tarefas, recompensas e dependências
- Índice navegável em cada capítulo

## Requisitos

- Python 3.8+
- Nenhuma dependência externa (biblioteca padrão apenas)
