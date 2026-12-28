// Tudo que vem do servidor entra por textContent, nunca por innerHTML: nome de personagem é texto de jogador.
const $ = (s) => document.querySelector(s);
const el = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto !== undefined && texto !== null) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};
const numero = (n) => n.toLocaleString("pt-BR");
const plural = (n, um, varios) => `${numero(n)} ${n === 1 ? um : varios}`;

async function api(caminho, dados) {
  let r;
  try {
    r = await fetch("/api/" + caminho, dados === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dados),
    });
  } catch {
    throw new Error("Sem conexão com o site. Confira sua internet e tente de novo.");
  }
  const corpo = await r.json().catch(() => ({}));
  if (!r.ok) {
    const erro = new Error(typeof corpo.detail === "string" ? corpo.detail : "Não deu certo. Confira os campos e tente de novo.");
    erro.status = r.status;
    throw erro;
  }
  return corpo;
}

/* ---------- páginas ---------- */
const paginas = [...document.querySelectorAll("[data-pagina]")];
const aoAbrir = { inicio: abrirInicio, cadastro: abrirCadastro, rankings: () => abrirRanking("s-reset"), noticias: abrirNoticias, noticia: abrirNoticia, conta: abrirConta, doar: abrirDoar, vip: abrirVip, recuperar: abrirRecuperar, "nova-senha": abrirNovaSenha };
const TITULO = document.title;
let atual = "";

function navegar(foco) {
  const pedida = location.hash.slice(1).split("=")[0]; // #nova-senha=<chave do e-mail>
  if (pedida === "conteudo") return;
  if (pedida === "novidades") { tipoDeNoticia = "atualizacao"; location.replace("#noticias"); return; } // o endereço de antes
  atual = paginas.some((p) => p.dataset.pagina === pedida) ? pedida : "inicio";
  paginas.forEach((p) => { p.hidden = p.dataset.pagina !== atual; });
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + (atual === "noticia" ? "noticias" : atual)) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const titulo = paginas.find((p) => !p.hidden).querySelector("h1").textContent;
  document.title = atual === "inicio" ? TITULO : `${titulo}, MU Fenrir`;
  if (foco) { window.scrollTo(0, 0); $("#conteudo").focus({ preventScroll: true }); }
  ceu.ajustar();
  aoAbrir[atual]?.();
}
window.addEventListener("hashchange", () => navegar(true));

/* ---------- capa: brasas do lado do fogo e faíscas azuis do lado do raio ---------- */
const ceu = (() => {
  const tela = $("#ceu"), botao = $("#parar"), g = tela.getContext("2d");
  const calmo = matchMedia("(prefers-reduced-motion: reduce)");
  let brasas = [], largura = 0, altura = 0, quadro = 0, tempo = 0, antes = 0, parado = false, visivel = true;
  const entre = (a, b) => a + Math.random() * (b - a);

  // Mancha de luz pronta: desenhar a mesma imagem custa bem menos que um degradê por brasa.
  function mancha(...cores) {
    const c = document.createElement("canvas"), m = c.getContext("2d"), d = m.createRadialGradient(32, 32, 0, 32, 32, 32);
    c.width = c.height = 64;
    cores.forEach(([onde, cor]) => d.addColorStop(onde, cor));
    m.fillStyle = d;
    m.fillRect(0, 0, 64, 64);
    return c;
  }
  const luz = mancha([0, "rgba(255,190,120,1)"], [.14, "rgba(255,130,50,.85)"], [.4, "rgba(220,70,15,.25)"], [1, "rgba(200,60,10,0)"]);
  const raio = mancha([0, "rgba(215,232,255,1)"], [.14, "rgba(120,170,255,.85)"], [.4, "rgba(50,100,230,.25)"], [1, "rgba(40,80,220,0)"]);

  function pintar() {
    g.clearRect(0, 0, largura, altura);
    brasas.forEach((b) => {
      const andado = (b.y + tempo * b.subida / altura) % 1; // 0 na base, 1 no alto, onde a brasa já apagou
      const x = b.x * largura + Math.sin(tempo * .6 + b.fase) * 22, y = altura * (1 - andado);
      g.globalAlpha = Math.min(1, andado * 8) * (1 - andado) * (.75 + .25 * Math.sin(tempo * 5 + b.fase * 9));
      g.drawImage(b.x < .5 ? luz : raio, x - b.r, y - b.r, b.r * 2, b.r * 2);
    });
    g.globalAlpha = 1;
  }

  function andar(agora) {
    quadro = 0;
    tempo += Math.min((agora - antes) / 1000, .05);
    antes = agora;
    pintar();
    agendar();
  }
  function agendar() {
    if (!quadro && !parado && !calmo.matches && visivel && largura && !document.hidden) quadro = requestAnimationFrame(andar);
  }
  function ajustar() {
    const densidade = Math.min(devicePixelRatio || 1, 2);
    largura = tela.clientWidth; altura = tela.clientHeight;
    botao.hidden = calmo.matches;
    if (!largura) return;
    tela.width = largura * densidade; tela.height = altura * densidade;
    g.setTransform(densidade, 0, 0, densidade, 0, 0);
    // As faíscas ficam nas laterais: o cavaleiro e o texto, no meio, continuam limpos.
    brasas = Array.from({ length: Math.round(Math.min(largura, 1800) / 20) }, (_, i) => ({ x: i % 2 ? entre(.7, 1) : entre(0, .3), y: Math.random(), r: entre(2.5, 8), subida: entre(16, 46), fase: entre(0, 6) }));
    pintar();
    antes = performance.now();
    agendar();
  }

  new ResizeObserver(ajustar).observe(tela);
  new IntersectionObserver(([e]) => { visivel = e.isIntersecting; antes = performance.now(); agendar(); }).observe(tela);
  document.addEventListener("visibilitychange", () => { antes = performance.now(); agendar(); });
  calmo.addEventListener("change", ajustar);
  botao.addEventListener("click", () => {
    parado = !parado;
    botao.textContent = parado ? "Retomar animação" : "Parar animação";
    antes = performance.now();
    agendar();
  });

  return { ajustar };
})();

/* ---------- início ---------- */
async function lerEstado() {
  const e = await api("estado").catch(() => ({ no_ar: false, online: 0 }));
  const estado = $("#estado"), texto = !e.no_ar ? "O servidor está iniciando ou em manutenção. Volte em alguns minutos."
    : e.online === 0 ? "Servidor no ar. Seja o primeiro a entrar."
    : `${plural(e.online, "jogador", "jogadores")} online agora`;
  estado.dataset.situacao = e.no_ar ? "no-ar" : "fora";
  if (estado.textContent !== texto) estado.textContent = texto; // não repete o anúncio no leitor de tela
  $("#fatos").classList.toggle("sem-noticias", !e.no_ar);
  const fatos = e.no_ar
    ? [numero(e.experiencia) + "x", e.nivel_maximo, e.nomes || e.servidores, e.contas ? numero(e.contas) : "Falta a sua"]
    : Array(4).fill("Indisponível");
  ["#f-exp", "#f-nivel", "#f-servidores", "#f-contas"].forEach((id, i) => { $(id).textContent = fatos[i]; });
  return e;
}

function linhaLider(nome, detalhe, classe) {
  const li = el("li", null, classe);
  li.append(el("b", nome), el("span", detalhe));
  return li;
}

async function abrirInicio() {
  lerEstado();
  mostrarUltimas();
  const lista = $("#lideres");
  try {
    const lideres = (await api("ranking/nivel")).slice(0, 5);
    lista.replaceChildren(...(lideres.length
      ? lideres.map((p) => linhaLider(p.nome, `nível ${p.nivel}` + (p.resets ? `, ${plural(p.resets, "reset", "resets")}` : "")))
      : [linhaLider("O primeiro lugar está livre", "pode ser seu"), ...Array.from({ length: 4 }, () => linhaLider("Vago", "", "vago"))]));
  } catch (erro) {
    lista.replaceChildren(el("li", erro.message, "recado"));
  }
}
setInterval(() => { if (atual === "inicio" && !document.hidden) lerEstado(); }, 60_000);

/* ---------- tabelas ---------- */
// Cada coluna: título, campo, classe. As "so-largo" somem no celular e viram a segunda linha do nome.
const TABELAS = {
  nivel: [["#", null, "lugar"], ["Personagem", "nome", "nome"], ["Classe", "classe", "so-largo"], ["Nível", "nivel", "num"], ["Master", "master", "num so-largo"], ["Resets", "resets", "num"], ["Guilda", "guilda", "so-largo"]],
  pk: [["#", null, "lugar"], ["Personagem", "nome", "nome"], ["Classe", "classe", "so-largo"], ["Nível", "nivel", "num so-largo"], ["Abates", "pk", "num"], ["Guilda", "guilda", "so-largo"]],
  semana: [["#", "lugar", "lugar"], ["Personagem", "nome", "nome"], ["Classe", "classe", "so-largo"], ["Guilda", "guilda", "so-largo"], ["Pontos", "pontos", "num"], ["Prêmio", "premio", "num premio so-largo"]],
  guildas: [["#", null, "lugar"], ["Guilda", "nome", "nome"], ["Pontos", "pontos", "num"], ["Membros", "membros", "num"]],
  personagens: [["Personagem", "nome", "nome"], ["Classe", "classe", "so-largo"], ["Nível", "nivel", "num"], ["Master", "master", "num so-largo"], ["Resets", "resets", "num"], ["Abates", "pk", "num so-largo"], ["Mapa", "mapa", "so-largo"]],
};
const RESUMO = {
  nivel: (l) => [l.classe, l.master && `master ${l.master}`, l.guilda],
  pk: (l) => [l.classe, `nível ${l.nivel}`, l.guilda],
  semana: (l) => [l.classe, l.guilda, l.premio && `prêmio: ${l.premio}`],
  guildas: () => [],
  personagens: (l) => [l.classe, l.master && `master ${l.master}`, l.pk && plural(l.pk, "abate", "abates"), l.mapa],
};

function preencher(tabela, tipo, linhas) {
  const colunas = TABELAS[tipo], cabeca = el("tr");
  colunas.forEach(([titulo, , classe]) => { const th = el("th", titulo, classe); th.scope = "col"; cabeca.append(th); });
  tabela.hidden = !linhas.length;
  tabela.tHead.replaceChildren(cabeca);
  tabela.tBodies[0].replaceChildren(...linhas.map((l, i) => {
    const tr = el("tr");
    colunas.forEach(([, campo, classe]) => {
      const valor = campo ? l[campo] : i + 1;
      const td = el("td", typeof valor === "number" ? numero(valor) : valor, classe);
      if (campo === "nome") {
        const resumo = RESUMO[tipo](l).filter(Boolean).join(", ");
        if (resumo) td.append(el("small", resumo));
      }
      tr.append(td);
    });
    return tr;
  }));
}

function recado(alvo, titulo, texto, acao) {
  alvo.replaceChildren(...(titulo ? [el("p", titulo), el("p", texto)] : []), ...(acao ? [acao] : []));
}
function atalho(texto, hash) {
  const a = el("a", texto, "botao");
  a.href = hash;
  return a;
}

const VAZIOS = {
  nivel: ["O primeiro lugar está livre", "Ninguém entrou no ranking ainda. Crie um personagem e assuma a ponta."],
  pk: ["Nenhum abate ainda", "A lista começa quando um jogador derrubar outro."],
  guildas: ["Nenhuma guilda ainda", "A primeira guilda criada no jogo aparece aqui."],
};
let pedido = 0;

// Os rankings da semana: o que a coluna conta e a regra. As mesmas regras estão na janela /ranking do jogo (publico/jogo/trava/RankingSemanal.cs).
const DA_MORTE = " A mesma vítima vale uma vez por dia. Não vale quem é da sua internet, do seu grupo ou da sua guilda, nem quem tem menos da metade dos seus resets.";
const SEMANA = {
  reset: ["Resets", "Resets", "Conta cada reset feito na semana. Os do bônus inicial ficam de fora."],
  pk: ["PK", "Mortes", "Contam as mortes que dão PK. Duelo, evento e legítima defesa ficam de fora." + DA_MORTE],
  heroi: ["Herói", "PKs mortos", "Conta matar quem está PK." + DA_MORTE],
  evento: ["Eventos", "Monstros", "Contam os monstros mortos nas arenas de evento, nas invasões e em Crywolf, para quem dá o último golpe."],
};
function premio(p) {
  return [p.goblin && `${numero(p.goblin)} Pontos Goblin`, p.coins && plural(p.coins, "Fenrir Coin", "Fenrir Coins")].filter(Boolean).join(" e ");
}
function faltam(fim) {
  const minutos = Math.max(1, Math.ceil((new Date(fim) - Date.now()) / 60_000)), dias = Math.floor(minutos / 1440), horas = Math.floor(minutos / 60) % 24;
  if (dias) return plural(dias, "dia", "dias") + (horas ? ` e ${plural(horas, "hora", "horas")}` : "");
  return horas ? plural(horas, "hora", "horas") : plural(minutos, "minuto", "minutos");
}
function mostrarSemana(tabela, tipo, dados) {
  const [, coluna, regra] = SEMANA[tipo], linhas = dados.lugares.filter((l) => l.tipo === tipo).map((l) => ({ ...l, premio: "" }));
  // Lugar premiado sem ninguém aparece como vago, com o prêmio à espera.
  for (const p of dados.premios) {
    linhas[p.lugar - 1] ??= { lugar: p.lugar, nome: "Vago", vago: true };
    linhas[p.lugar - 1].premio = premio(p);
  }
  TABELAS.semana[4][0] = coluna;
  preencher(tabela, "semana", linhas);
  linhas.forEach((l, i) => tabela.tBodies[0].rows[i].classList.toggle("vago", !!l.vago));
  const prazo = $("#prazo"), [quando, texto] = prazo.children;
  if (dados.premios.length) {
    quando.firstChild.textContent = `Termina em ${faltam(dados.premios[0].fim)}`;
    quando.lastChild.textContent = "domingo, 23:59, em Brasília";
  }
  texto.textContent = regra;
  prazo.hidden = false;
  $("#vencedores").hidden = !dados.vencedores.length;
  $("#vencedores .vencedores").replaceChildren(...Object.entries(SEMANA).map(([chave, [titulo]]) => {
    const grupo = el("div"), lista = el("ol"), deste = dados.vencedores.filter((v) => v.tipo === chave);
    lista.append(...(deste.length ? deste.map((v) => { const li = el("li"); li.append(el("b", v.nome), el("span", numero(v.pontos))); return li; }) : [el("li", "Ninguém pontuou", "ninguem")]));
    grupo.append(el("h3", titulo), lista);
    return grupo;
  }));
}

async function abrirRanking(tipo) {
  const semana = tipo.startsWith("s-") && tipo.slice(2);
  document.querySelectorAll("[data-periodo]").forEach((b) => b.setAttribute("aria-pressed", (b.dataset.periodo === "semana") === !!semana));
  document.querySelectorAll("[data-abas]").forEach((a) => { a.hidden = (a.dataset.abas === "semana") !== !!semana; });
  $("#prazo").hidden = $("#vencedores").hidden = true;
  $("#ranking-nota").textContent = semana
    ? "O prêmio cai na conta quando a semana vira. Os Pontos Goblin entram com você no jogo. Cada conta aparece uma vez, com o melhor personagem."
    : "Os números mudam quando o jogo salva o personagem, o que acontece de tempos em tempos e ao sair.";
  const tabela = $("#tabela"), alvo = $("#ranking-recado"), meu = ++pedido;
  document.querySelectorAll("[data-ranking]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.ranking === tipo));
  tabela.hidden = true;
  tabela.className = "com-podio";
  alvo.replaceChildren(...Array.from({ length: 5 }, () => el("div", undefined, "espera")));
  try {
    const linhas = await api(semana ? "semana" : "ranking/" + tipo);
    if (meu !== pedido) return; // já trocaram de aba
    if (semana) { mostrarSemana(tabela, semana, linhas); return recado(alvo); }
    preencher(tabela, tipo, linhas);
    if (linhas.length) recado(alvo); else recado(alvo, ...VAZIOS[tipo], tipo === "nivel" ? atalho("Criar conta", "#cadastro") : null);
  } catch (erro) {
    if (meu !== pedido) return;
    const botao = el("button", "Tentar de novo", "botao");
    botao.type = "button";
    botao.addEventListener("click", () => abrirRanking(tipo));
    recado(alvo, "O ranking não carregou", erro.message, botao);
  }
}
document.querySelectorAll("[data-ranking]").forEach((b) => b.addEventListener("click", () => abrirRanking(b.dataset.ranking)));
document.querySelectorAll("[data-periodo]").forEach((b) => b.addEventListener("click", () => abrirRanking(b.dataset.periodo === "semana" ? "s-reset" : "nivel")));

/* ---------- notícias ---------- */
// Duas fontes numa lista só: o que a equipe publica pelo painel (/api/noticias) e o que mudou em cada versão (novidades.json, que também
// alimenta o launcher). Entrada do arquivo sem data é a versão que ainda não saiu: não aparece.
const GRUPOS = { novo: "Novo", melhorou: "Melhorias", corrigido: "Correções" };
const TIPOS = { atualizacao: "Atualização", evento: "Evento", aviso: "Aviso" };
const SEM_NOTICIAS = {
  evento: ["Nenhum evento marcado", "Quando a equipe marcar um, ele aparece aqui com dia e hora."],
  aviso: ["Nenhum aviso", "Manutenção e mudanças de regra aparecem aqui."],
};
let tipoDeNoticia = "", falhouEquipe = false;
const dia = (quando) => new Date(quando).toLocaleDateString("pt-BR", { day: "numeric", month: "long", year: "numeric" });
const diaEHora = (quando) => {
  const d = new Date(quando), ano = d.getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" };
  const hora = d.getHours() + "h" + (d.getMinutes() ? String(d.getMinutes()).padStart(2, "0") : "");
  return `${d.toLocaleDateString("pt-BR", { day: "numeric", month: "long", ...ano })}, às ${hora}`;
};

async function lerNovidades() {
  const r = await fetch("/novidades.json", { cache: "no-cache" });
  if (!r.ok) throw new Error("novidades: " + r.status);
  return (await r.json()).filter((v) => v.data).map((v) => ({
    chave: v.versao, tipo: "atualizacao", titulo: `Versão ${v.versao}`, resumo: v.resumo, publicada: v.data + "T12:00:00-03:00", versao: v,
  }));
}

async function lerNoticias() {
  const [equipe, versoes] = await Promise.allSettled([api("noticias"), lerNovidades()]);
  falhouEquipe = equipe.status === "rejected";
  if (falhouEquipe && versoes.status === "rejected") throw equipe.reason;
  const lista = [...(equipe.value || []).map((n) => ({ ...n, chave: String(n.id) })), ...(versoes.value || [])];
  return lista.sort((a, b) => !!b.fixada - !!a.fixada || new Date(b.publicada) - new Date(a.publicada));
}

// Evento diz quando acontece; o resto, quando foi publicado.
function quando(n) {
  const agora = Date.now(), inicio = n.inicio && new Date(n.inicio), fim = n.fim && new Date(n.fim);
  if (n.tipo !== "evento" || !inicio) return [dia(n.publicada), ""];
  if (fim && fim <= agora) return [`Terminou em ${dia(fim)}`, "passou"];
  if (inicio <= agora && fim) return [`Acontecendo agora, até ${diaEHora(fim)}`, "agora"];
  return inicio <= agora ? [`Desde ${diaEHora(inicio)}`, ""] : [`Começa em ${diaEHora(inicio)}`, "vem"];
}
function assunto(n) {
  const p = el("p", null, "assunto"), [texto, estado] = quando(n), q = el("span", texto, estado);
  p.append(el("b", TIPOS[n.tipo]), q);
  p.dataset.tipo = n.tipo;
  return p;
}
function pintura(n) {
  const e = el("div", n.versao ? n.versao.versao : null, n.versao ? "arte numero" : "arte");
  e.dataset.arte = n.versao ? "nenhuma" : n.arte;
  if (!n.versao) e.setAttribute("aria-hidden", "true");
  return e;
}

// Na lista, a versão já aparece grande no lugar da pintura: o título diz o que mudou.
function chamada(n, classe, nivel = "h2") {
  const a = el("a", null, "chamada-noticia " + classe), corpo = el("div");
  a.href = "#noticia=" + encodeURIComponent(n.chave);
  corpo.append(assunto(n), ...(n.versao && classe === "linha" ? [el(nivel, n.resumo, "mudou")] : [el(nivel, n.titulo), el("p", n.resumo, "resumo")]));
  a.append(pintura(n), corpo);
  return a;
}

async function mostrarUltimas() {
  const lista = await lerNoticias().catch(() => []);
  $("#ultimas").hidden = !lista.length;
  $("#ultimas-lista").replaceChildren(...lista.slice(0, 3).map((n, i) => chamada(n, i ? "curta" : "cartaz", "h3")));
}

function tentarDeNovo(alvo, titulo, erro, abrir) {
  const botao = el("button", "Tentar de novo", "botao");
  botao.type = "button";
  botao.addEventListener("click", abrir);
  recado(alvo, titulo, erro.message, botao);
}

async function abrirNoticias() {
  const alvo = $("#noticias-recado"), quadro = $("#lista-noticias");
  document.querySelectorAll("[data-tipo][aria-pressed]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.tipo === tipoDeNoticia));
  try {
    const todas = await lerNoticias(), lista = todas.filter((n) => !tipoDeNoticia || n.tipo === tipoDeNoticia);
    $("#noticias-falha").hidden = !falhouEquipe;
    quadro.replaceChildren(...lista.map((n, i) => chamada(n, i || n.versao ? "linha" : "cartaz")));
    if (lista.length) recado(alvo); else recado(alvo, ...(SEM_NOTICIAS[tipoDeNoticia] || ["Nenhuma notícia ainda", "Volte em breve."]));
  } catch (erro) {
    quadro.replaceChildren();
    tentarDeNovo(alvo, "As notícias não carregaram", erro, abrirNoticias);
  }
}
document.querySelectorAll("[data-tipo][aria-pressed]").forEach((b) => b.addEventListener("click", () => { tipoDeNoticia = b.dataset.tipo; abrirNoticias(); }));

function escreverVersao(v) {
  return Object.entries(GRUPOS).filter(([g]) => v[g]?.length).flatMap(([g, nome]) => {
    const lista = el("ul", null, g);
    lista.append(...v[g].map((texto) => el("li", texto)));
    return [el("h2", nome), lista];
  });
}

async function abrirNoticia() {
  const chave = decodeURIComponent(location.hash.split("=").slice(1).join("=")), pagina = $("#materia"), texto = $("#noticia-texto");
  const cabeca = pagina.querySelector("header"), titulo = pagina.querySelector("h1"), linha = pagina.querySelector(".linha-fina");
  pagina.setAttribute("aria-busy", "true");
  try {
    const n = (await lerNoticias()).find((x) => x.chave === chave);
    if (atual !== "noticia" || !location.hash.endsWith("=" + encodeURIComponent(chave))) return; // já saíram daqui
    if (!n) throw new Error(falhouEquipe ? "Confira sua internet e tente de novo." : "Ela pode ter saído do ar.");
    cabeca.dataset.arte = n.versao ? "nenhuma" : n.arte;
    cabeca.querySelector(".assunto").replaceWith(assunto(n));
    titulo.textContent = n.titulo;
    linha.textContent = n.resumo;
    document.title = `${n.titulo}, MU Fenrir`;
    texto.replaceChildren(...(n.versao ? escreverVersao(n.versao) : escrever(n.texto)));
  } catch (erro) {
    cabeca.dataset.arte = "nenhuma";
    cabeca.querySelector(".assunto").replaceChildren();
    titulo.textContent = "Não achamos esta notícia";
    linha.textContent = erro.message;
    texto.replaceChildren();
  } finally {
    pagina.removeAttribute("aria-busy");
  }
}

/* ---------- formulários ---------- */
class ErroDeCampo extends Error {
  constructor(campo, texto) { super(texto); this.campo = campo; }
}
// Mesmas regras do servidor, que continua sendo quem decide. Aqui só evita uma viagem e aponta o campo.
function conferirUsuario(usuario) {
  if (!/^[a-z0-9]{4,10}$/i.test(usuario.trim())) throw new ErroDeCampo("usuario", "O usuário precisa ter de 4 a 10 letras ou números, sem acentos.");
}
function conferirEmail(email, repetido = email) {
  if (!/^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(email.trim())) throw new ErroDeCampo("email", "Digite um e-mail válido, como nome@exemplo.com.");
  if (email.trim().toLowerCase() !== repetido.trim().toLowerCase()) throw new ErroDeCampo("email2", "Os dois e-mails estão diferentes.");
}
function conferirSenha(campo, senha) {
  if (!/^[\x21-\x7e]{8,20}$/.test(senha)) throw new ErroDeCampo(campo, "A senha precisa ter de 8 a 20 caracteres, sem espaços nem acentos.");
}

function formulario(id, enviando, enviar) {
  const form = $(id), aviso = form.querySelector(".aviso"), botao = form.querySelector("[type=submit]"), rotulo = botao.textContent;
  const limpar = () => form.querySelectorAll("[aria-invalid]").forEach((c) => c.removeAttribute("aria-invalid"));
  const mostrar = form.querySelector("[data-mostrar]");
  const senhas = [...form.querySelectorAll("[type=password]")];
  mostrar?.addEventListener("change", () => senhas.forEach((s) => { s.type = mostrar.checked ? "text" : "password"; }));
  form.addEventListener("reset", () => senhas.forEach((s) => { s.type = "password"; }));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    if (botao.getAttribute("aria-busy")) return;
    aviso.className = "aviso";
    aviso.textContent = "";
    limpar();
    form.append(aviso);
    botao.setAttribute("aria-busy", "true");
    botao.textContent = enviando;
    try {
      const certo = await enviar(Object.fromEntries(new FormData(form)));
      form.reset();
      if (certo) { aviso.classList.add("certo"); aviso.textContent = certo; }
    } catch (erro) {
      const campo = erro.campo && form.elements[erro.campo];
      if (campo) { campo.after(aviso); campo.setAttribute("aria-invalid", "true"); campo.focus({ preventScroll: true }); }
      aviso.textContent = erro.message;
      (campo || aviso).scrollIntoView({ block: "center" });
    } finally {
      botao.removeAttribute("aria-busy");
      botao.textContent = rotulo;
    }
  });
}

async function abrirCadastro() {
  $("#cadastro-pronto").hidden = true;
  $("#form-cadastro").hidden = false;
  const e = await lerEstado(), aviso = $("#cadastro-aviso");
  aviso.textContent = e.cadastro === false ? "O cadastro está fechado no momento."
    : e.no_ar ? "" : "O servidor está iniciando ou em manutenção. O cadastro volta junto com ele, em alguns minutos.";
  aviso.hidden = !aviso.textContent;
  $("#form-cadastro [type=submit]").disabled = e.cadastro === false;
}
$("#outra").addEventListener("click", () => { abrirCadastro(); $("#c-usuario").focus(); });

formulario("#form-cadastro", "Criando...", async ({ usuario, email, email2, senha, senha2, apelido }) => {
  conferirUsuario(usuario);
  conferirEmail(email, email2);
  conferirSenha("senha", senha);
  if (senha !== senha2) throw new ErroDeCampo("senha2", "As duas senhas estão diferentes.");
  const r = await api("cadastro", { usuario, email, senha, apelido });
  $("#conta-criada").textContent = r.usuario;
  $("#form-cadastro").hidden = $("#cadastro-aviso").hidden = true;
  $("#cadastro-pronto").hidden = false;
  $("#cadastro-pronto").focus();
});

/* ---------- doação e VIP: a conta que vale é a do servidor; aqui é a prévia ---------- */
let faixas = [], doacaoAberta = null, automatica = false, espera = 0, vip = null;
// As duas páginas dividem o quadro do Pix, que muda de lugar conforme a que está aberta.
const PAGAR = {
  doar: { calculo: "#doar-calculo", form: "#form-doar", lista: "#doar-minhas", voltar: "Mudar o valor", nome: "doação",
    pago: (n) => `Obrigado! O Pix da doação nº ${n} caiu e as Fenrir Coins já estão na sua conta.`, vencido: "Este Pix venceu. Gere outro para doar." },
  vip: { calculo: "#vip-compra", form: "#form-vip", lista: "#vip-minhas", voltar: "Voltar", nome: "compra",
    pago: (n) => `Obrigado! O Pix da compra nº ${n} caiu e o VIP já está na sua conta.`, vencido: "Este Pix venceu. Gere outro para comprar." },
};
const SITUACAO = { aguardando: "esperando a equipe", confirmada: "confirmada", recusada: "a equipe não achou o Pix", estornada: "devolvida" };
const faixaDe = (reais) => faixas.find((f) => reais <= f.ate);
const comBonus = (reais, f) => reais + Math.floor(reais * f.bonus / 100);
function calcularDoacao() {
  const reais = Number($("#d-reais").value), certo = Number.isInteger(reais) && reais >= 1, f = certo ? faixaDe(reais) : null;
  $("#d-coins").textContent = f ? numero(comBonus(reais, f)) : "0";
  $("#d-vezes").textContent = f ? (f.bonus ? `${numero(reais)} mais ${f.bonus}% de bônus` : "Cada real vale 1 Fenrir Coin") : `Digite um valor inteiro, de 1 a ${numero(faixas.at(-1)?.ate ?? 10000)} reais.`;
  document.querySelectorAll("#faixas li").forEach((li, i) => li.classList.toggle("atual", faixas[i] === f));
}
function mostrarFaixas() {
  $("#faixas").replaceChildren(...faixas.map((f, i) => {
    const antes = i ? faixas[i - 1].ate : 0, ultima = i === faixas.length - 1, redondo = i ? antes + 1 : 20, li = el("li");
    li.append(el("span", !i ? `até R$ ${numero(f.ate)}` : ultima ? `R$ ${numero(antes + 1)} ou mais` : `R$ ${numero(antes + 1)} a R$ ${numero(f.ate)}`),
      el("b", f.bonus ? `+${f.bonus}%` : "1 por 1"), el("small", `R$ ${numero(redondo)} = ${numero(comBonus(redondo, f))} Fenrir Coins`));
    return li;
  }));
}
function passoDoar(pagando) {
  const p = PAGAR[atual];
  $(p.calculo).after($("#doar-pix"));
  $(p.calculo).hidden = pagando;
  $("#pix-voltar").textContent = p.voltar;
  $("#doar-pix").hidden = !pagando;
  $("#pix-aviso").textContent = "";
  clearTimeout(espera);
}
// Mercado Pago: a página pergunta de tempos em tempos até o Pix cair, vencer ou a pessoa sair dela.
function esperarPix(n, desde = Date.now(), pagina = atual) {
  const p = PAGAR[pagina];
  espera = setTimeout(async () => {
    if (atual !== pagina || doacaoAberta !== n || $("#doar-pix").hidden) return;
    let situacao = "aberta";
    if (!document.hidden) {
      try { ({ situacao } = await api("doacao/situacao/" + n)); }
      catch (erro) { if (erro.status === 401 || erro.status === 404) { $("#pix-aviso").textContent = erro.message; return; } }
    }
    if (atual !== pagina || doacaoAberta !== n || $("#doar-pix").hidden) return;
    if (situacao === "aberta") return esperarPix(n, desde, pagina);
    passoDoar(false);
    const aviso = $(p.form + " .aviso"), certo = situacao === "confirmada";
    aviso.className = certo ? "aviso certo" : "aviso";
    aviso.textContent = certo ? p.pago(n)
      : situacao === "vencida" ? p.vencido
        : situacao === "aguardando" ? `O valor pago na ${p.nome} nº ${n} veio diferente. A equipe vai conferir.` : `Pagamento nº ${n}: ${SITUACAO[situacao] ?? situacao}.`;
    aviso.scrollIntoView({ block: "center" });
    listarDoacoes().catch(() => {});
    if (pagina === "vip") mostrarMeuVip().catch(() => {});
  }, Date.now() - desde < 600000 ? 5000 : 20000);
}
async function abrirDoar() {
  const aviso = $("#doar-aviso");
  aviso.hidden = true;
  passoDoar(false);
  try {
    const d = await api("doacao");
    faixas = d.faixas;
    automatica = d.automatica;
    $("#d-pagador").hidden = !automatica;
    $("#d-prazo").textContent = automatica ? "Entram na conta sozinhas, assim que o Pix cai." : "Entram na conta depois que a equipe confere o Pix. Pode levar algumas horas.";
    mostrarFaixas();
    calcularDoacao();
    $("#form-doar [type=submit]").disabled = !d.aberta;
    if (!d.aberta) { aviso.textContent = "A doação ainda não abriu. Volte em breve."; aviso.hidden = false; }
    await listarDoacoes();
  } catch (erro) {
    aviso.textContent = erro.message;
    aviso.hidden = false;
  }
}
async function listarDoacoes() {
  let minhas = [];
  try { minhas = await api("doacao/minhas"); } catch (erro) { if (erro.status !== 401) throw erro; }
  if (!PAGAR[atual]) return;
  const secao = $(PAGAR[atual].lista);
  minhas = minhas.filter((m) => (m.dias > 0) === (atual === "vip"));
  secao.hidden = !minhas.length;
  secao.querySelector("ul").replaceChildren(...minhas.map((m) => {
    const li = el("li");
    li.append(el("div", `Nº ${m.id}: R$ ${numero(m.centavos / 100)} por ${m.dias ? `VIP de ${m.dias} dias` : plural(m.coins, "Fenrir Coin", "Fenrir Coins")}`), el("span", SITUACAO[m.situacao]));
    return li;
  }));
}
$("#d-reais").addEventListener("input", calcularDoacao);
$("#pix-copiar").addEventListener("click", async (ev) => {
  const campo = $("#pix-codigo");
  try { await navigator.clipboard.writeText(campo.value); ev.target.textContent = "Código copiado"; }
  catch { campo.focus(); campo.select(); ev.target.textContent = "Selecionado: copie"; }
});
$("#pix-voltar").addEventListener("click", () => { passoDoar(false); $(PAGAR[atual].form + " [type=submit]").focus(); });
$("#pix-paguei").addEventListener("click", async (ev) => {
  const aviso = $("#pix-aviso");
  ev.target.disabled = true;
  try {
    await api("doacao/paguei", { numero: doacaoAberta });
    passoDoar(false);
    const recado = $(PAGAR[atual].form + " .aviso");
    recado.className = "aviso certo";
    recado.textContent = `Obrigado! A ${PAGAR[atual].nome} nº ${doacaoAberta} foi para a equipe conferir.`;
    await listarDoacoes();
  } catch (erro) { aviso.textContent = erro.message; }
  ev.target.disabled = false;
});
formulario("#form-doar", "Gerando o Pix...", async ({ reais, email }) => {
  if (!/^\d+$/.test(reais) || !faixaDe(Number(reais)) || Number(reais) < 1) throw new ErroDeCampo("reais", `Digite um valor inteiro, de 1 a ${numero(faixas.at(-1).ate)} reais.`);
  if (automatica && !email.trim()) throw new ErroDeCampo("email", "Digite o seu e-mail.");
  let r;
  try { r = await api("doacao", { reais: Number(reais), email: automatica ? email : "" }); }
  catch (erro) { if (erro.status === 401) throw new Error("Entre em Minha conta antes de doar: é nela que as Fenrir Coins entram."); throw erro; }
  mostrarPix(r, `Pague R$ ${numero(Number(reais))} e receba ${numero(r.coins)} Fenrir Coins`);
  setTimeout(() => { $("#d-reais").value = reais; $("#pagador-email").value = email; calcularDoacao(); });
});
function mostrarPix(r, titulo) {
  doacaoAberta = r.numero;
  $("#pix-qr").src = r.qr;
  $("#pix-codigo").value = r.codigo;
  $("#pix-titulo").textContent = titulo;
  $("#pix-nome").textContent = r.nome ? `Confira se quem recebe é ${r.nome}.` : "";
  $("#pix-copiar").textContent = "Copiar o código";
  passoDoar(true);
  $("#pix-paguei").hidden = r.automatica;
  $("#pix-espera").hidden = !r.automatica;
  $("#pix-espera").textContent = r.automatica ? "Esperando o Pix. Assim que ele cair, esta página avisa. O código vale por 1 hora." : "";
  if (r.automatica) esperarPix(r.numero);
  $("#doar-pix").focus();
}

async function mostrarMeuVip() {
  const meu = $("#vip-meu");
  let v;
  try { v = await api("vip/meu"); } catch (erro) {
    if (erro.status !== 401) throw erro;
    const entrar = el("a", "Entre em Minha conta");
    entrar.href = "#conta";
    meu.replaceChildren(entrar, " antes de comprar: é nela que o VIP entra.");
    return;
  }
  meu.textContent = v.sem_prazo ? "Sua conta é VIP, sem prazo."
    : v.ate ? `Sua conta é VIP até ${new Date(v.ate).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}.` : "Sua conta ainda não é VIP.";
  if (v.sem_prazo) $("#form-vip [type=submit]").disabled = true;
}
async function abrirVip() {
  const aviso = $("#vip-aviso");
  aviso.hidden = true;
  passoDoar(false);
  try {
    vip = await api("vip");
    $("#vip-reais").textContent = numero(vip.reais);
    document.querySelectorAll(".vip-dias").forEach((e) => { e.textContent = vip.dias; });
    $("#vip-pagador").hidden = !vip.automatica;
    $("#vip-prazo").textContent = vip.automatica ? "O VIP entra sozinho assim que o Pix cai, até com você no jogo." : "O VIP entra depois que a equipe confere o Pix. Pode levar algumas horas.";
    $("#form-vip [type=submit]").disabled = !vip.aberta;
    if (!vip.aberta) { aviso.textContent = "O VIP não está à venda agora. Volte em breve."; aviso.hidden = false; }
    await mostrarMeuVip();
    await listarDoacoes();
  } catch (erro) {
    aviso.textContent = erro.message;
    aviso.hidden = false;
  }
}
formulario("#form-vip", "Gerando o Pix...", async ({ email }) => {
  if (!vip) throw new Error("O preço ainda não carregou. Atualize a página.");
  if (vip.automatica && !email.trim()) throw new ErroDeCampo("email", "Digite o seu e-mail.");
  let r;
  try { r = await api("vip", { reais: vip.reais, email: vip.automatica ? email : "" }); }
  catch (erro) { if (erro.status === 401) throw new Error("Entre em Minha conta antes de comprar: é nela que o VIP entra."); throw erro; }
  mostrarPix(r, `Pague R$ ${numero(vip.reais)} e receba ${r.dias} dias de VIP`);
  setTimeout(() => { $("#vip-email").value = email; });
});

formulario("#form-entrar", "Entrando...", async ({ usuario, senha }) => {
  if (!usuario.trim()) throw new ErroDeCampo("usuario", "Digite o usuário.");
  if (!senha) throw new ErroDeCampo("senha", "Digite a senha.");
  await api("entrar", { usuario, senha });
  await abrirConta();
});

formulario("#form-senha", "Trocando...", async ({ atual: antiga, nova, nova2 }) => {
  if (!antiga) throw new ErroDeCampo("atual", "Digite a senha atual.");
  conferirSenha("nova", nova);
  if (nova !== nova2) throw new ErroDeCampo("nova2", "As duas senhas novas estão diferentes.");
  await api("senha", { atual: antiga, nova });
  return "Senha trocada. Use a nova no jogo e aqui.";
});

function mostrarEmail(email) {
  $("#sem-email").hidden = !!email;
  $("#email-titulo").textContent = email ? "Trocar o e-mail" : "Cadastrar o e-mail";
  $("#email-atual").textContent = email ? `Hoje: ${email}` : "";
  $("#email-atual").hidden = !email;
}
formulario("#form-email", "Salvando...", async ({ email, email2, senha }) => {
  conferirEmail(email, email2);
  if (!senha) throw new ErroDeCampo("senha", "Digite a senha da conta.");
  mostrarEmail((await api("email", { email, senha })).email);
  return "E-mail salvo.";
});

async function abrirConta() {
  let conta = null;
  try { conta = await api("conta"); } catch (erro) { if (erro.status !== 401) $("#form-entrar .aviso").textContent = erro.message; }
  $("#conta-fora").hidden = !!conta;
  $("#conta-dentro").hidden = $("#sair").hidden = !conta;
  $("#conta-titulo").textContent = conta ? `Olá, ${conta.usuario}` : "Minha conta";
  if (conta) {
    mostrarEmail(conta.email);
    preencher($("#personagens"), "personagens", conta.personagens);
    if (conta.personagens.length) recado($("#personagens-recado"));
    else recado($("#personagens-recado"), "Nenhum personagem ainda", "O primeiro se cria dentro do jogo.", atalho("Baixar o jogo", "#baixar"));
  }
}
$("#sair").addEventListener("click", async () => { await api("sair", {}).catch(() => {}); abrirConta(); });

/* ---------- recuperar a conta ---------- */
function abrirRecuperar() {
  $("#recuperar-pronto").hidden = true;
  $("#form-recuperar").hidden = false;
}
$("#recuperar-outro").addEventListener("click", () => { abrirRecuperar(); $("#r-email").focus(); });

formulario("#form-recuperar", "Enviando...", async ({ email }) => {
  conferirEmail(email);
  await api("recuperar", { email });
  $("#recuperar-email").textContent = email.trim();
  $("#form-recuperar").hidden = true;
  $("#recuperar-pronto").hidden = false;
  $("#recuperar-pronto").focus();
});

const chaveDoLink = () => location.hash.split("=")[1] ?? "";
function recadoNovaSenha(titulo, texto, ...acoes) {
  const alvo = $("#nova-senha-recado"), botoes = el("p", null, "acoes");
  acoes.forEach((a) => a.classList.add("grande"));
  botoes.append(...acoes);
  alvo.replaceChildren(el("h2", titulo), el("p", texto), ...(acoes.length ? [botoes] : []));
  $("#form-nova-senha").hidden = $("#nova-senha-lembretes").hidden = true;
  alvo.hidden = false;
}
async function abrirNovaSenha() {
  const chave = chaveDoLink();
  recadoNovaSenha("Conferindo o link...", "");
  try {
    if (!chave) throw Object.assign(new Error("Abra o link que chegou no seu e-mail, ou peça outro."), { status: 410 });
    const { usuario } = await api("recuperar/conta", { chave });
    if (chaveDoLink() !== chave) return; // já abriram outro link
    $("#form-nova-senha").reset();
    $("#n-usuario").value = usuario;
    $("#nova-senha-recado").hidden = true;
    $("#form-nova-senha").hidden = $("#nova-senha-lembretes").hidden = false;
  } catch (erro) {
    if (chaveDoLink() !== chave) return;
    if (erro.status === 410) return recadoNovaSenha("Este link não serve mais", erro.message, atalho("Pedir outro link", "#recuperar"));
    const botao = el("button", "Tentar de novo", "botao");
    botao.type = "button";
    botao.addEventListener("click", abrirNovaSenha);
    recadoNovaSenha("Não deu para conferir o link", erro.message, botao);
  }
}

formulario("#form-nova-senha", "Salvando...", async ({ usuario, nova, nova2 }) => {
  conferirSenha("nova", nova);
  if (nova !== nova2) throw new ErroDeCampo("nova2", "As duas senhas novas estão diferentes.");
  try { await api("recuperar/senha", { chave: chaveDoLink(), nova }); }
  catch (erro) {
    if (erro.status !== 410) throw erro;
    return recadoNovaSenha("Este link não serve mais", erro.message, atalho("Pedir outro link", "#recuperar"));
  }
  history.replaceState(null, "", "#nova-senha"); // o link já foi usado
  const baixar = atalho("Baixar o jogo", "#baixar");
  baixar.classList.add("vazado");
  recadoNovaSenha("Senha nova salva", `Use-a com o usuário ${usuario}, no jogo e aqui.`, atalho("Ver minha conta", "#conta"), baixar);
  $("#nova-senha-recado").focus();
});

/* ---------- copiar e enviar ---------- */
function responder(botao, texto) {
  const antes = botao.dataset.rotulo ||= botao.textContent;
  botao.textContent = texto;
  setTimeout(() => { botao.textContent = antes; }, 2000);
}
$("#mandar").addEventListener("click", async (ev) => {
  const url = location.origin + "/#baixar";
  if (navigator.share) return navigator.share({ title: TITULO, url }).catch(() => {}); // fechou a janela de envio
  try { await navigator.clipboard.writeText(url); responder(ev.target, "Link copiado"); }
  catch { responder(ev.target, "Copie da barra de endereço"); }
});

navegar(false);
