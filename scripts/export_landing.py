"""Bundle the product tour into one shareable HTML file, with no dependencies."""
import base64
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def main():
    static=ROOT/'static'
    html=(static/'landing.html').read_text()
    html=html.replace('<link rel="stylesheet" href="landing.css">','<style>'+ (static/'landing.css').read_text()+'</style>')
    html=html.replace('<script src="landing.js" defer></script>','')
    html=html.replace('</body>','<script>'+ (static/'landing.js').read_text()+'</script></body>')
    logo='data:image/svg+xml;base64,'+base64.b64encode((static/'favicon.svg').read_bytes()).decode()
    html=html.replace('"favicon.svg"','"'+logo+'"')
    target=ROOT/'docs/pathway-demo.html'
    target.write_text(html)
    print(target)

if __name__=='__main__':main()
