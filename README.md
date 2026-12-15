# Instagram @cazeshoes no automático

Todo dia uma tarefa do Claude cria 3 posts (feed, reels e story), coloca na **fila** e um robô no GitHub
publica cada um no horário, pela API oficial do Instagram. Ninguém precisa aprovar post por post
(autorização do dono em 08/12/2026).

```
Tarefa diária do Claude ──> criativos/ (HTML + Playwright + ffmpeg) ──> fila/ + fila/fila.json ──> git push
                                                                                     │
GitHub Pages (pages.yml) publica fila/ ──> endereço público das mídias               │
GitHub Actions (instagram.yml, a cada 30 min) ──> robo/postar.py ──> Instagram @cazeshoes
GitHub Actions (acionar.yml, quando a fila muda) ──> espera o horário do post e aciona o instagram.yml
```

## Pastas

| Caminho | O que é |
|---|---|
| `assets/img/` | Fotos reais dos produtos e o logo oficial (`logo.png`, `logo-sticker.png`). Só use estas. |
| `assets/fontes/`, `assets/gsap.min.js` | Fontes Baloo 2 e Nunito e a animação (funcionam sem internet). |
| `criativos/base.css`, `criativos/lib.js` | Identidade do site: azul-marinho #0a1a3f, azul #0090ff, amarelo #ffc018, vermelho #ff3030, verde #48c048, barra arco-íris. |
| `criativos/modelos/` | Modelos aprovados (feed, reels e story). Copie um, mude texto e fotos, ou crie um novo no mesmo estilo. |
| `criativos/render.py` | Gera PNG (`still`), quadros de conferência (`frames:1,4,12`) ou o MP4 (`video`). |
| `fila/fila.json` | Fila de publicação. |
| `dados/historico.json` | Temas já usados (para não repetir). |
| `dados/postados.json` | O que o robô já publicou (não editar). |

## Gerar um criativo

```bash
pip install playwright && python3 -m playwright install chromium   # uma vez por sessão
python3 criativos/render.py criativos/modelos/feed-lista-natal.html 1080 1350 still
python3 criativos/render.py criativos/modelos/reel-kits-natal.html 1080 1920 frames:1.5,4,12   # conferir antes
python3 criativos/render.py criativos/modelos/reel-kits-natal.html 1080 1920 video
```

Modelos animados: timeline GSAP pausada, `window.DUR` e `window.setT(t)`. Caminhos relativos
(`../../assets/img/...`, `../base.css`). Feed 1080x1350; story e reels 1080x1920 com 220 px livres em cima
e 380 px livres embaixo. Reels de 7 a 20 s, gancho nos 2 primeiros segundos, texto queimado no vídeo.
Emojis não renderizam na arte: use ícones SVG. Emojis só na legenda.

## Fila

Arquivos finais em `fila/` com nome `AAAA-MM-DD-<tipo>-<assunto>.<ext>` (minúsculas, números e hífen).
Feed em JPG (qualidade 92), story em JPG ou MP4, reels em MP4 H.264 + AAC (até 60 s, menos de 50 MB).
Um item por post em `fila/fila.json`:

```json
{"id": "2026-12-09-feed-presente", "tipo": "feed", "arquivos": ["2026-12-09-feed-presente.jpg"],
 "legenda": "...", "quando": "2026-12-09T12:30:00-03:00"}
```

`tipo`: `feed`, `reels` (pode ter `"capa": "<jpg>"`), `story` ou `carrossel` (até 10 arquivos).
`quando` no futuro, pelo menos 40 min depois do push. O robô tira da fila o que publicou e apaga os arquivos.

## Primeira configuração (uma vez só)

1. Repositório **público** no GitHub com estes arquivos.
2. Settings → Pages → Source: **GitHub Actions**.
3. Settings → Secrets and variables → Actions:
   - segredo `IG_TOKEN`: token da @cazeshoes gerado no app "Caze Publicador" (developers.facebook.com,
     app 1172479595289923 → Casos de uso → Instagram API → Gerar tokens de acesso → Generate token).
     Vale 60 dias e o robô renova sozinho toda semana (a validade fica em `dados/token.json`);
   - variável `IG_USER_ID`: 17841447218028074 (@cazeshoes);
   - segredo opcional `GH_PAT`: token do GitHub com permissão de escrever segredos neste repositório, para o
     robô gravar sozinho um token novo caso a Meta troque o token na renovação.
4. Actions → **Instagram** → Run workflow, para testar (com a fila vazia, só confere os segredos).

## Manual de conteúdo (o que a tarefa diária segue)

**Todo dia: 1 feed (12h30), 1 reels (12h30) e 1 story (18h).** Sem pedir aprovação (autorização do dono em 08/12/2026).

Referências para observar (o que postam, formatos, ganchos, o que tem mais curtidas e visualizações):
os perfis oficiais das maiores marcas de calçado infantil do Brasil (Bibi, Pampili, Klin, Molekinha, Kidy,
Ortopé, Pé com Pé, Grendene Kids) e o que aparecer de calçado e moda infantil em alta no Reels. Pode copiar a IDEIA e o FORMATO,
nunca o texto, a foto, a música ou a marca de outra empresa.

Formatos que mais funcionam em calçado infantil:
- Gancho de 1 frase nos 2 primeiros segundos ("3 motivos pra...", "Comenta o número da cor favorita",
  "Presente que sai da caixa e vai brincar", "POV: acertou o número de primeira").
- Enquete e escolha: "1, 2, 3 ou 4?", "qual combina mais?", "time caramelo ou time marinho?".
- Utilidade que se salva: tabela de tamanhos em cm, como medir o pé, como limpar, checklist de volta às aulas.
- Datas do momento, com contagem verdadeira: Natal, férias, volta às aulas, Dia das Crianças, Páscoa.
- Oferta clara: preço do par, kits 2/3/4, frete grátis com 3 pares, 3x sem juros a partir de 4 pares.
- Prova real: fotos reais da marca (assets/img), bastidores da fábrica em Nova Serrana só com foto/vídeo real.
- Trends de áudio: o áudio é escolhido na publicação; na fila vai o vídeo com áudio mudo.

Variedade de fotos e vídeos (pedido do dono em 15/12/2026, obrigatório todo dia):
- Antes de criar, liste TUDO que há em `assets/img/` e, se existir, em `assets/video/`, e veja em `dados/historico.json`
  (campo `fotos`) o que saiu nos últimos 7 dias. Comece pelo que nunca foi usado ou está há mais tempo parado.
- Não repita a foto principal de nenhum post dos últimos 7 dias, nem a mesma foto em dois posts do mesmo dia.
  Se o acervo não der conta, repita a mais antiga e avise no resumo do fim que faltam fotos novas.
- Mesma cena em cor diferente conta como foto repetida (ex.: `caramelo.jpg`, `marinho.jpg` e `preto.jpg` são o mesmo
  cenário; `caramelo-b.jpg`, `marinho-b.jpg` e `preto-b.jpg` também). E há cópias com outro nome: `branco-b` = `foto-branco-05`,
  `branco-par` = `foto-branco-04`, `branco` = `foto-branco-02`, `menina` = `foto-branco-01`, `caramelo` = `foto-caramelo-01`,
  `marinho` = `foto-marinho-01`, `preto` = `foto-preto-01`, e `-b` = `-02` em caramelo, marinho e preto.
- No Reels, use pelo menos 3 cenários diferentes e, quando houver vídeo real em `assets/video/`, pelo menos 1 trecho dele
  (sem o áudio original). Varie também o visual: fundo, enquadramento, close de detalhe, cor dominante.
- Em cada linha nova de `dados/historico.json`, acrescente `"fotos": ["arquivo.jpg", ...]` com tudo que apareceu no post.

Regras que nunca mudam:
- Linguagem infantil SEMPRE neutra e familiar: nada que possa ter duplo sentido ou conotação sexual,
  nada sobre corpo de criança, nada de "gatinha", "gato", "sexy", "crush", "musa" e parecidos.
  Prefira "criançada", "os pequenos", "a criança", "pra brincar", "pra escola".
- Sem rosto de criança que não esteja nas fotos da marca; sem marcas, personagens ou logos de terceiros.
- Só gatilhos verdadeiros: preço, kit e frete conferidos no site (cazeshoes.com.br) no dia; prazo só se
  for real; nada de "últimas unidades" sem estoque conferido; nada de depoimento inventado.
- Chamada sempre para o site: "link na bio" / "cazeshoes.com.br". Nunca para Shopee ou outro marketplace.
