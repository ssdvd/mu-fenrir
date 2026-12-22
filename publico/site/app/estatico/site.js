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
const aoAbrir = { inicio: abrirInicio, cadastro: abrirCadastro, rankings: () => abrirRanking("nivel"), conta: abrirConta };
const TITULO = document.title;
let atual = "";

function navegar(foco) {
  const pedida = location.hash.slice(1);
  if (pedida === "conteudo") return;
  atual = paginas.some((p) => p.dataset.pagina === pedida) ? pedida : "inicio";
  paginas.forEach((p) => { p.hidden = p.dataset.pagina !== atual; });
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + atual) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  const titulo = paginas.find((p) => !p.hidden).querySelector("h1").textContent;
  document.title = atual === "inicio" ? TITULO : `${titulo}, Munin`;
  if (foco) { window.scrollTo(0, 0); $("#conteudo").focus({ preventScroll: true }); }
  ceu.ajustar();
  aoAbrir[atual]?.();
}
window.addEventListener("hashchange", () => navegar(true));

/* ---------- céu da capa: neve e um corvo voando para cada jogador online ---------- */
const ceu = (() => {
  const tela = $("#ceu"), botao = $("#parar"), g = tela.getContext("2d");
  const calmo = matchMedia("(prefers-reduced-motion: reduce)");
  let corvos = [], flocos = [], largura = 0, altura = 0, quadro = 0, tempo = 0, antes = 0, parado = false, visivel = true;
  const entre = (a, b) => a + Math.random() * (b - a);

  function desenharCorvo(c) {
    // Voam em volta do sol, longe do texto.
    const estreito = largura < 640, a = c.fase + tempo * c.passo;
    const x = largura * (estreito ? .5 : .77) + Math.cos(a) * c.raio * (estreito ? largura * .52 : Math.min(largura * .27, 400));
    const y = altura * (estreito ? .69 : .44) + (Math.sin(a) * c.raio * .2 + c.desvio) * altura;
    const t = c.tamanho * (1 + Math.sin(a) * .25) * (estreito ? .75 : 1);
    // Bate as asas por um tempo e depois plana.
    const plana = Math.sin(tempo * .5 + c.fase * 3) > .3;
    const asa = plana ? .55 : .25 + .75 * Math.sin(tempo * c.batida + c.fase * 9);
    g.save();
    g.translate(x, y);
    g.scale(Math.sin(a) > 0 ? -t : t, t);
    g.rotate(-.1);
    g.beginPath();
    // Corpo com bico e cauda em leque, asa de perto e asa de longe.
    g.moveTo(1.15, -.04); g.lineTo(.86, -.16); g.quadraticCurveTo(.3, -.24, -.55, -.03); g.lineTo(-1.1, -.06); g.lineTo(-1.16, .12); g.lineTo(-.6, .12); g.quadraticCurveTo(.3, .3, .86, .06); g.closePath();
    g.moveTo(.5, -.08); g.quadraticCurveTo(.5, -.8 * asa, .05, -1.05 * asa); g.lineTo(-.75, -1.6 * asa); g.lineTo(-.62, -1.2 * asa); g.lineTo(-.85, -1.1 * asa); g.lineTo(-.58, -.8 * asa); g.quadraticCurveTo(-.5, -.3 * asa, -.4, .02); g.closePath();
    g.moveTo(.55, -.08); g.quadraticCurveTo(.75, -.8 * asa, .5, -1.05 * asa); g.lineTo(.02, -1.5 * asa); g.lineTo(-.05, -.9 * asa); g.lineTo(.1, -.05); g.closePath();
    g.fill();
    g.restore();
  }

  function pintar() {
    g.clearRect(0, 0, largura, altura);
    g.fillStyle = "#07131b";
    corvos.forEach(desenharCorvo);
    g.fillStyle = "rgba(233,240,241,.75)";
    g.beginPath();
    flocos.forEach((f) => {
      const x = (f.x * largura + Math.sin(tempo * .4 + f.fase) * 18 + tempo * 9) % largura, y = (f.y * altura + tempo * f.queda) % altura;
      g.moveTo(x + f.r, y); g.arc(x, y, f.r, 0, 7);
    });
    g.fill();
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
    const escala = Math.min(devicePixelRatio || 1, 2);
    largura = tela.clientWidth; altura = tela.clientHeight;
    botao.hidden = calmo.matches;
    if (!largura) return;
    tela.width = largura * escala; tela.height = altura * escala;
    g.setTransform(escala, 0, 0, escala, 0, 0);
    flocos = Array.from({ length: Math.round(largura / 22) }, () => ({ x: Math.random(), y: Math.random(), r: entre(.7, 2.1), queda: entre(14, 34), fase: entre(0, 6) }));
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

  return {
    ajustar,
    // Acima de 90 o céu vira mancha; o número exato fica no texto.
    povoar(online) {
      const n = Math.min(online, 90);
      corvos.length = Math.min(corvos.length, n);
      while (corvos.length < n) {
        corvos.push({ fase: entre(0, 6.28), raio: entre(.35, 1), passo: entre(.05, .13), desvio: entre(-.1, .1), tamanho: entre(8, 17), batida: entre(7, 10) });
      }
      if (largura) pintar();
    },
  };
})();

/* ---------- início ---------- */
async function lerEstado() {
  const e = await api("estado").catch(() => ({ no_ar: false, online: 0 }));
  ceu.povoar(e.online);
  const estado = $("#estado"), texto = !e.no_ar ? "O servidor está iniciando ou em manutenção. Volte em alguns minutos."
    : e.online === 0 ? "Servidor no ar. Seja o primeiro a entrar."
    : `${plural(e.online, "jogador", "jogadores")} online agora, um corvo no céu para cada um.`;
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
  guildas: [["#", null, "lugar"], ["Guilda", "nome", "nome"], ["Pontos", "pontos", "num"], ["Membros", "membros", "num"]],
  personagens: [["Personagem", "nome", "nome"], ["Classe", "classe", "so-largo"], ["Nível", "nivel", "num"], ["Master", "master", "num so-largo"], ["Resets", "resets", "num"], ["Abates", "pk", "num so-largo"], ["Mapa", "mapa", "so-largo"]],
};
const RESUMO = {
  nivel: (l) => [l.classe, l.master && `master ${l.master}`, l.guilda],
  pk: (l) => [l.classe, `nível ${l.nivel}`, l.guilda],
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

async function abrirRanking(tipo) {
  const tabela = $("#tabela"), alvo = $("#ranking-recado"), meu = ++pedido;
  document.querySelectorAll("[data-ranking]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.ranking === tipo));
  tabela.hidden = true;
  tabela.className = "com-podio";
  alvo.replaceChildren(...Array.from({ length: 5 }, () => el("div", undefined, "espera")));
  try {
    const linhas = await api("ranking/" + tipo);
    if (meu !== pedido) return; // já trocaram de aba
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

/* ---------- formulários ---------- */
class ErroDeCampo extends Error {
  constructor(campo, texto) { super(texto); this.campo = campo; }
}
// Mesmas regras do servidor, que continua sendo quem decide. Aqui só evita uma viagem e aponta o campo.
function conferirUsuario(usuario) {
  if (!/^[a-z0-9]{4,10}$/i.test(usuario.trim())) throw new ErroDeCampo("usuario", "O usuário precisa ter de 4 a 10 letras ou números, sem acentos.");
}
function conferirSenha(campo, senha) {
  if (!/^[\x21-\x7e]{8,20}$/.test(senha)) throw new ErroDeCampo(campo, "A senha precisa ter de 8 a 20 caracteres, sem espaços nem acentos.");
}

function formulario(id, enviando, enviar) {
  const form = $(id), aviso = form.querySelector(".aviso"), botao = form.querySelector("[type=submit]"), rotulo = botao.textContent;
  const limpar = () => form.querySelectorAll("[aria-invalid]").forEach((c) => c.removeAttribute("aria-invalid"));
  const mostrar = form.querySelector("[data-mostrar]");
  const senhas = [...form.querySelectorAll("[type=password]")];
  mostrar.addEventListener("change", () => senhas.forEach((s) => { s.type = mostrar.checked ? "text" : "password"; }));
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

formulario("#form-cadastro", "Criando...", async ({ usuario, senha, senha2, apelido }) => {
  conferirUsuario(usuario);
  conferirSenha("senha", senha);
  if (senha !== senha2) throw new ErroDeCampo("senha2", "As duas senhas estão diferentes.");
  const r = await api("cadastro", { usuario, senha, apelido });
  $("#conta-criada").textContent = r.usuario;
  $("#form-cadastro").hidden = $("#cadastro-aviso").hidden = true;
  $("#cadastro-pronto").hidden = false;
  $("#cadastro-pronto").focus();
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

async function abrirConta() {
  let conta = null;
  try { conta = await api("conta"); } catch (erro) { if (erro.status !== 401) $("#form-entrar .aviso").textContent = erro.message; }
  $("#conta-fora").hidden = !!conta;
  $("#conta-dentro").hidden = $("#sair").hidden = !conta;
  $("#conta-titulo").textContent = conta ? `Olá, ${conta.usuario}` : "Minha conta";
  if (conta) {
    preencher($("#personagens"), "personagens", conta.personagens);
    if (conta.personagens.length) recado($("#personagens-recado"));
    else recado($("#personagens-recado"), "Nenhum personagem ainda", "O primeiro se cria dentro do jogo, em Odin ou em Thor.", atalho("Baixar o jogo", "#baixar"));
  }
}
$("#sair").addEventListener("click", async () => { await api("sair", {}).catch(() => {}); abrirConta(); });

/* ---------- copiar e enviar ---------- */
function responder(botao, texto) {
  const antes = botao.dataset.rotulo ||= botao.textContent;
  botao.textContent = texto;
  setTimeout(() => { botao.textContent = antes; }, 2000);
}
$("#copiar").addEventListener("click", async (ev) => {
  try { await navigator.clipboard.writeText($("#comando").textContent); responder(ev.target, "Copiado"); }
  catch { getSelection().selectAllChildren($("#comando")); responder(ev.target, "Selecionado"); }
});
$("#mandar").addEventListener("click", async (ev) => {
  const url = location.origin + "/#baixar";
  if (navigator.share) return navigator.share({ title: TITULO, url }).catch(() => {}); // fechou a janela de envio
  try { await navigator.clipboard.writeText(url); responder(ev.target, "Link copiado"); }
  catch { responder(ev.target, "Copie da barra de endereço"); }
});

navegar(false);
