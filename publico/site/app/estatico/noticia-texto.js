// Como o texto de uma notícia vira página. Usado pelo site e pela prévia da tela da equipe (publico/jogo/mercado/noticias), para as duas mostrarem igual.
// Nada entra por innerHTML. Precisa da função el(), que as duas páginas têm.
// O texto da equipe: linha em branco separa parágrafos, "## " faz subtítulo, "- " faz lista, **negrito** e endereços viram links.
function comMarcas(alvo, texto) {
  texto.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s<>"]*[^\s<>".,;:!?)])/).forEach((parte) => {
    if (/^\*\*[^*]+\*\*$/.test(parte)) alvo.append(el("b", parte.slice(2, -2)));
    else if (/^https?:\/\//.test(parte)) {
      const a = el("a", parte.replace(/^https?:\/\/(www\.)?/, "").replace(/\/$/, ""));
      a.href = parte;
      if (!parte.startsWith(location.origin + "/")) { a.target = "_blank"; a.rel = "noopener noreferrer"; }
      alvo.append(a);
    } else if (parte) alvo.append(parte);
  });
  return alvo;
}
function escrever(texto) {
  const blocos = [];
  let lista = null, paragrafo = null;
  texto.split("\n").forEach((crua) => {
    const linha = crua.trim();
    if (linha.startsWith("- ")) {
      if (!lista) blocos.push(lista = el("ul"));
      lista.append(comMarcas(el("li"), linha.slice(2)));
      paragrafo = null;
      return;
    }
    lista = null;
    if (!linha) { paragrafo = null; return; }
    if (linha.startsWith("## ")) { blocos.push(comMarcas(el("h2"), linha.slice(3))); paragrafo = null; return; }
    if (paragrafo) paragrafo.append(el("br")); else blocos.push(paragrafo = el("p"));
    comMarcas(paragrafo, linha);
  });
  return blocos;
}
