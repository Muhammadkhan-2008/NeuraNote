import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from rag.vectorstore import query
from rag.llm import get_llm_response

def generate_mindmap_html(topic: str = "") -> str:
    """Generate interactive mind map as HTML using markmap."""
    search_q = topic if topic else "main topics overview structure"
    chunks = query(search_q, n_results=8)
    if not chunks:
        return "<p>No sources found. Add sources first!</p>"
    
    context = "\n\n".join(c["text"] for c in chunks[:5])
    title = topic if topic else "Knowledge Map"

    prompt = f"""Create a comprehensive mind map in Markdown outline format for the topic/content below.
Use # for root, ## for main branches, ### for sub-branches, #### for leaves.
Make it informative with 3-4 levels deep. Cover all key concepts.

CONTENT:
{context}

Return ONLY the markdown outline, nothing else. Start with # {title}"""
    
    markdown = get_llm_response(prompt)
    
    # Build HTML with markmap CDN
    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>NeuraNote Mind Map</title>
<style>
  body {{ margin: 0; padding: 0; background: #0f172a; }}
  #mindmap {{ width: 100vw; height: 100vh; }}
  .markmap-node circle {{ fill: #6366f1; }}
  .markmap-node text {{ fill: #e2e8f0; font-size: 14px; }}
  .markmap-link {{ stroke: #6366f1; stroke-opacity: 0.5; }}
</style>
</head>
<body>
<svg id="mindmap"></svg>
<script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<script src="https://cdn.jsdelivr.net/npm/markmap-view@0.17"></script>
<script src="https://cdn.jsdelivr.net/npm/markmap-lib@0.17"></script>
<script>
const markdown = {repr(markdown)};
const {{ Markmap, loadCSS, loadJS }} = window.markmap;
const {{ Transformer }} = window.markmap;
const transformer = new Transformer();
const {{ root, features }} = transformer.transform(markdown);
const {{ styles, scripts }} = transformer.getUsedAssets(features);
if (styles) loadCSS(styles);
if (scripts) loadJS(scripts, {{ getMarkmap: () => window.markmap }});
Markmap.create('#mindmap', {{
  colorFreezeLevel: 2,
  initialExpandLevel: 3,
  pan: true,
  zoom: true,
}}, root);
</script>
</body>
</html>"""
    return html

def generate_mindmap_mermaid(topic: str = "") -> str:
    """Generate Mermaid mindmap syntax."""
    search_q = topic if topic else "main topics overview"
    chunks = query(search_q, n_results=6)
    if not chunks:
        return "mindmap\n  root(No sources)"
    
    context = "\n\n".join(c["text"] for c in chunks[:4])
    title = topic if topic else "Knowledge"

    prompt = f"""Create a Mermaid mindmap diagram for this content.
Use proper Mermaid mindmap syntax. Keep it clean with 2-3 levels.

CONTENT:
{context}

Return ONLY valid Mermaid mindmap syntax like:
mindmap
  root({title})
    Topic1
      Subtopic1
      Subtopic2
    Topic2
      Subtopic3"""
    
    return get_llm_response(prompt)
