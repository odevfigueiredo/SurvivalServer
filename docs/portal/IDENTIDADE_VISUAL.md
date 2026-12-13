# Identidade visual do Survival Server

A Ruby 5 usa uma grade centrada nos ícones e um dock de cinco destinos. A organização e a hierarquia visual tomam como referência a [tela inicial do umbrelOS](https://umbrel.com/umbrelos). O Survival Server tem uma marca própria, 27 pictogramas de navegação e recursos, 52 ícones de aplicativos e sistemas no tema Ruby e quatro fundos ilustrados.

O botão **Início** usa uma [cabana](../../static/ruby-icons/cabin.svg). A marca Refúgio continua no login, no cabeçalho e no ícone de instalação.

## Refúgio

A silhueta do **S** une o telhado de um abrigo às duas bandejas do servidor. O pinheiro e a barraca aparecem no espaço entre o telhado e a bandeja superior. A entrada coral da barraca é o único detalhe colorido do símbolo.

A cor primária da marca é **`#750327`** (RGB 117, 3, 39), o rubi predominante da referência escolhida. A letra é marfim `#FAF3EA` e a barraca usa coral `#FA674B`. No ícone, o fundo é opaco e uniforme até o contorno arredondado. Na versão sem fundo, os indicadores e o espaço em torno da barraca também são transparentes. O símbolo claro funciona melhor sobre fundos escuros.

<p align="center"><img src="../../static/brand/survival-server.png" width="176" alt="Refúgio, um S com pinheiro, barraca e três indicadores de servidor"></p>

Os botões primários, as abas ativas do tema Ruby e a barra do cliente Android usam o mesmo rubi. Os textos sobre superfícies escuras usam tons claros para manter o contraste. As cores de estado, os ícones dos aplicativos e as opções de destaque por conta conservam as próprias cores.

[Seis estudos em S](variantes-s/survival-s.png) · [Arquivos vetoriais dos estudos](variantes-s/). A versão final do estudo 03 usa a cor medida na referência e o mesmo arredondamento dos ícones de aplicativos.

## Navegação

O início separa favoritos, recursos locais, acessos recentes e métricas. Aplicativos agrupa atalhos cadastrados e atalhos do Servidor e oferece filtros por categoria. No desktop, o menu lateral começa recolhido para novas contas. A preferência salva de cada conta continua valendo.

## Arquivos

| Arte | Local | Formato |
| --- | --- | --- |
| Marca com fundo rubi | [SVG](../../static/brand/survival-server.svg) · [PNG](../../static/brand/survival-server.png) | Vetor e PNG RGBA de 1024 × 1024. |
| Versão quadrada opaca | [SVG](../../static/brand/survival-server-quadrado.svg) · [PNG](../../static/brand/survival-server-quadrado.png) | Para sistemas que recortam os próprios cantos. |
| Símbolo sem fundo | [SVG](../../static/brand/simbolo.svg) · [PNG](../../static/brand/simbolo.png) | Vetor e PNG RGBA de 1024 × 1024. |
| Aplicativos e sistemas | [Catálogo](../../static/ruby-icons/services/) · [Prancha Ruby](../galeria/ruby5/icones-ruby.png) | 52 SVG e 40 alternativas em WebP. |
| Logo, favicon e launcher Android | [Logo web](../../static/ruby-icons/home.webp) e [recurso Android](../../android/app/src/main/res/drawable-nodpi/ic_survival.webp) | WebP RGBA, 512 × 512. Os dois arquivos têm os mesmos bytes. |
| Pictogramas de módulos, atalhos e dock | [Coleção local](../../static/ruby-icons/) | 27 WebP RGBA, 224 × 224. |
| Fundo do portal e login Ruby | [Papel de parede](../../static/images/ruby-wallpaper.webp) | WebP, 1600 × 900. |
| Novos fundos | [Floresta](../../static/images/ruby-wallpaper-pine.webp), [Noturno](../../static/images/ruby-wallpaper-nocturne.webp) e [Dunas](../../static/images/ruby-wallpaper-dunes.webp) | WebP, 1600 × 900. |
| Controles pequenos e indicadores | [Lucide](../../static/vendor/ruby5-icons.svg) | SVG local. |

O conjunto final usa símbolos marfim em bases foscas de baixa saturação. Os pictogramas vieram de três pranchas com uma grade de 3 × 3. A exportação extraiu as máscaras de luminosidade e aplicou a mesma proporção, área útil e raio de canto a toda a coleção. O ícone do portal e do Android foi exportado do SVG com fundo rubi.

## Ícones de serviços

A aba **Ruby** reúne 40 serviços e 12 sistemas ou plataformas. Os desenhos em SVG combinam o marfim da coleção com a cor predominante de cada produto. Veja a [seleção no portal](../galeria/ruby5/icones-1366.png).

A aba **Originais** oferece 40 imagens WebP do projeto [Dashboard Icons](https://github.com/homarr-labs/dashboard-icons/tree/a3b1928ca23eb004d33577c7473474aeb0d58bef/webp), distribuídas sob a [licença Apache 2.0](../../static/ruby-icons/services/LICENSE.txt). Os nomes dos arquivos seguem os da pasta `webp/` de origem, exceto `kiwix-light.webp`, salvo como `kiwix.webp`. As marcas pertencem aos respectivos titulares. A escolha de um ícone não instala o serviço.

## Prompts do ImageGen

Todos os prompts abaixo foram executados na ferramenta integrada `image_gen`.

### Refúgio

O terceiro estudo foi escolhido para o portal e o Android. Este foi o pedido inicial para essa variante.

~~~text
Use case: logo-brand. Design ONE new minimalist app-icon variant for Survival Server. The attached original icon only sets the palette and family. Create a substantially new silhouette. At a glance the symbol MUST read as a bold, beautifully drawn upright capital S, with a visible top-right endpoint, bottom-left endpoint and a descending diagonal center stroke. This S IS the picture, integrating both the survival and local server themes. Build a single smart monogram with broad strokes and intentional negative space. No extra letters or words. Flat two-dimensional geometric vector shapes, refined proportions, perfectly sharp edges, optically centered, very legible at 32px. Warm ivory #FBF5EB shape + one small coral #F36B4F accent, on a totally solid dark ruby #850E2C rounded square app icon reaching the edges of the image, radius 22 percent, transparent outside corners, perfectly flat colors. No gradients, no texture, no shadows, no 3D mockup, no white frame and no scene. Square canvas. Leave 14% padding each side inside the ruby tile. No generic typeface. Variant 3. A faceted bold geometric S monogram shaped like a hexagonal log cabin. Its peaked top stroke forms the pitched roof of an A-frame wilderness shelter and turns down to the right into the top server slot. Within the roof, a tiny triangular tent entrance in coral. An angular S zigzag joins the roof to the lower rack unit with two discreet round indicator holes at bottom left, with the base of the S following the bottom of a hexagon. Harmoniously balanced negative spaces, thick strokes and no extra objects.

~~~

A segunda etapa usou a imagem escolhida como referência para isolar a cor de fundo. A finalização no [SVG da marca](../../static/brand/survival-server.svg) fixou as cores e o raio dos cantos. O [símbolo](../../static/brand/simbolo.svg) usa a mesma geometria, sem o retângulo rubi.

~~~text
Use case: logo-brand. Exact cleanup of this Survival Server app icon. Keep the entire existing ivory hexagonal S monogram, tent, pine tree cutout, all three indicator holes, design, position and size exactly unchanged. Replace the background with one perfectly flat, solid opaque deep berry ruby #750327 filling the entire square DIRECTLY to all four edges and all four corners. Fill any formerly transparent or black corners with the SAME solid ruby. Square image with square corners, no rounded tile. All internal negative spaces are also that same #750327, without texture. Preserve the original warm ivory #FAF3EA of the S and the small coral #FA674B triangle. Use only pure flat colors, zero texture, zero lighting effects or shadows, no pixelated border, no vignette, no gradients, no noise, no text, no mockup or outer frame.

~~~

### Símbolos de arquivo, mídia e rede

~~~text
Use case: logo-brand. Asset type: production glyph sprite sheet for an independent, minimal home-server desktop launcher. Orthographic square image. EXACTLY nine symbols aligned on a mathematical three by three grid. The column centers are 1/6, 1/2, 5/6 of canvas width. The row centers are 1/6, 1/2, 5/6 of canvas height. All art must be uniformly simple, opaque warm ivory (#F5EEE8) with sharp silhouettes on a completely flat, opaque near-black graphite background (#201A21). Fill the entire sheet with exactly that flat background, no squares behind glyphs, just the nine individual pictograms floating on the even opaque field with large gaps. Each glyph must fit comfortably within about half of its cell in both dimensions, with similar stroke visual weight and amount of ink. Precision vector-style geometric illustration, slight corner rounding, friendly legibility at tiny icon size, flat warm white strokes/fills with consistent weight. NO TEXT, no title, no grid lines, no floating tiles, no gradients, no cast shadows, no black smudges, no texture, no reflection, no glow, no brand assets, no extra dots. Treat this as graphic design combining nine distinct existing meanings into an original family with neutral styling. Row 1 left to right: one simple archive box with lid and circular history arrow, three standing book spines, three simple isometric cubes in a pyramid. Row 2: one simple closed file folder with a tab, open book with central crease, folded three-panel map with single location pin. Row 3: rectangular monitor with zigzag status line, pair of connected eighth notes, two Wi-Fi arcs and one dot. Preserve this order exactly.
~~~

### Símbolos de galeria, segurança e navegação

~~~text
Use case: logo-brand. Asset type: production glyph sprite sheet for an independent, minimal home-server desktop launcher. Orthographic square image. EXACTLY nine symbols aligned on a mathematical three by three grid. The column centers are 1/6, 1/2, 5/6 of canvas width. The row centers are 1/6, 1/2, 5/6 of canvas height. All art must be uniformly simple, opaque warm ivory (#F5EEE8) with sharp silhouettes on a completely flat, opaque near-black graphite background (#201A21). Fill the entire sheet with exactly that flat background, no squares behind glyphs, just the nine individual pictograms floating on the even opaque field with large gaps. Each glyph must fit comfortably within about half of its cell in both dimensions, with similar stroke visual weight and amount of ink. Precision vector-style geometric illustration, slight corner rounding, friendly legibility at tiny icon size, flat warm white strokes/fills with consistent weight. NO TEXT, no title, no grid lines, no floating tiles, no gradients, no cast shadows, no black smudges, no texture, no reflection, no glow, no brand assets, no extra dots. Treat this as graphic design combining nine distinct existing meanings into an original family with neutral styling. Row 1 left to right: rectangular photo frame with mountain peaks and one sun, protective shield with a tiny house-roof cutout, simple six-tooth gear with circular center hole. Row 2: upward arrow coming from an open tray, two circular arrows chasing each other, right-pointing play triangle inside a landscape screen. Row 3: four geometric rounded squares arranged two-by-two, one clean jigsaw puzzle piece, two horizontal slider tracks and two knobs. Preserve this order exactly.
~~~

### Fundo do portal

~~~text
Use case: stylized-concept. Asset type: original wide 16:9 subdued wallpaper behind a home-server app launcher. Abstract macro photograph of two broad folded sheets of dark graphite paper with a single softly illuminated oxblood ruby edge running diagonally in the lower right quadrant. Very dark charcoal and blackberry with muted wine. Wall-to-wall texture, gentle depth and finely grained matte surfaces, elegant and architectural. Broad unobstructed dark negative space across the center and left for large UI labels, no text or icons, no symbols or product marks, no glare, no neon light. Soft contrast, preserve shadows. Looks designed as a calm premium operating system desktop background.
~~~

## Ampliação do catálogo

A terceira prancha do ImageGen reúne terminal, nuvem, câmera, sino, roteador, escudo com marca de verificação, disco, coração e globo. A exportação usou a mesma máscara e a mesma escala das anteriores. Os novos fundos representam uma floresta com neblina, uma dobra em azul profundo e dunas ao entardecer. A opção Curvas de nível é desenhada pelo CSS. [Galeria de fundos](../galeria/ruby5/fundos.png) · [Personalização no celular](../galeria/ruby5/personalizar-390.png).

## Validação

O Edge executou o fluxo de login, busca, atalhos, favoritos, filtro por categoria e dock em 1920, 1366, 768, 390 e 320 px. A galeria mostra [Início](../galeria/ruby5/inicio-1366.png), [Aplicativos](../galeria/ruby5/apps-1366.png) e [Início no celular](../galeria/ruby5/inicio-390.png).

O APK debug compilou com SDK 36 e passou no lint. O ícone interno do APK tem o mesmo SHA-256 que a arte do portal. As [capturas do Android](../galeria/README.md#android) mostram a marca Refúgio em uma sessão de demonstração no emulador Android 15. O APK da release pública segue com os recursos do build publicado.
