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
const aoAbrir = { inicio: abrirInicio, cadastro: abrirCadastro, rankings: () => abrirRanking("nivel"), conta: abrirConta, doar: abrirDoar };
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
  document.title = atual === "inicio" ? TITULO : `${titulo}, MU Fenrir`;
  if (foco) { window.scrollTo(0, 0); $("#conteudo").focus({ preventScroll: true }); }
  ceu.ajustar();
  aoAbrir[atual]?.();
}
window.addEventListener("hashchange", () => navegar(true));

/* ---------- capa: brasas subindo, névoa e, no escuro da base, um par de olhos para cada jogador online ---------- */
const ceu = (() => {
  const tela = $("#ceu"), cena = $("#cena"), botao = $("#parar"), g = tela.getContext("2d");
  const calmo = matchMedia("(prefers-reduced-motion: reduce)");
  let matilha = [], brasas = [], largura = 0, altura = 0, quadro = 0, tempo = 0, antes = 0, parado = false, visivel = true;
  let escala = 1, livre = [0, 0]; // escala da cena e o trecho ocupado pela pedra do lobo, em pixels da tela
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
  const bruma = mancha([0, "rgba(140,160,190,.5)"], [.5, "rgba(120,140,170,.2)"], [1, "rgba(110,130,160,0)"]);
  const nevoa = Array.from({ length: 6 }, (_, i) => ({ x: i / 6 + entre(0, .1), y: entre(690, 860), largo: entre(620, 980), alto: entre(110, 190), passo: entre(5, 11) }));

  function desenharOlhos(o) {
    const t = o.tamanho * Math.max(escala, .75), y = altura - (900 - o.y) * escala;
    let x = o.x * (largura - (livre[1] - livre[0]));
    if (x > livre[0]) x += livre[1] - livre[0]; // ninguém fica na frente da pedra
    const aberto = calmo.matches ? 1 : Math.min(1, Math.abs(Math.sin(tempo * o.passo + o.fase)) * 9); // pisca de vez em quando
    g.globalAlpha = .55 * aberto;
    g.drawImage(luz, x - t * 6, y - t * 4, t * 12, t * 8);
    g.globalAlpha = 1;
    [-1, 1].forEach((lado) => {
      g.beginPath();
      g.ellipse(x + lado * t * 1.3, y, t, t * .5 * aberto, lado * -.35, 0, 7);
      g.fill();
    });
  }

  function pintar() {
    g.clearRect(0, 0, largura, altura);
    g.globalAlpha = .3;
    nevoa.forEach((n) => {
      const w = n.largo * Math.max(escala, .6), volta = largura + w, x = (n.x * volta + tempo * n.passo) % volta - w;
      g.drawImage(bruma, x, altura - (900 - n.y) * escala - n.alto * escala / 2, w, n.alto * escala);
    });
    g.fillStyle = "#ffa24a";
    matilha.forEach(desenharOlhos);
    brasas.forEach((b) => {
      const andado = (b.y + tempo * b.subida / altura) % 1; // 0 na base, 1 no alto, onde a brasa já apagou
      const x = (b.x * largura + Math.sin(tempo * .6 + b.fase) * 22 + andado * 60) % largura, y = altura * (1 - andado);
      g.globalAlpha = Math.min(1, andado * 8) * (1 - andado) * (.75 + .25 * Math.sin(tempo * 5 + b.fase * 9));
      g.drawImage(luz, x - b.r, y - b.r, b.r * 2, b.r * 2);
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
    // A cena cobre o próprio quadro e fica presa embaixo; o canvas acompanha a mesma conta do object-fit.
    escala = Math.max(cena.clientWidth / 1800, cena.clientHeight / 900);
    const inicio = (cena.clientWidth - 1800 * escala) * parseFloat(getComputedStyle(cena).objectPosition) / 100;
    livre = [850, 1700].map((x) => Math.min(largura, Math.max(0, inicio + x * escala)));
    brasas = Array.from({ length: Math.round(Math.min(largura, 1800) / 20) }, () => ({ x: Math.random(), y: Math.random(), r: entre(2.5, 8), subida: entre(16, 46), fase: entre(0, 6) }));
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
    // Acima de 90 os olhos viram mancha; o número exato fica no texto.
    povoar(online) {
      const n = Math.min(online, 90);
      matilha.length = Math.min(matilha.length, n);
      while (matilha.length < n) {
        matilha.push({ x: entre(.02, .98), y: entre(705, 815), tamanho: entre(2.4, 3.8), passo: entre(.25, .6), fase: entre(0, 6.28) });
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
    : `${plural(e.online, "jogador", "jogadores")} online agora, um par de olhos em brasa para cada um.`;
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
function conferirEmail(email) {
  if (!/^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(email.trim())) throw new ErroDeCampo("email", "Digite um e-mail válido, como nome@exemplo.com.");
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

formulario("#form-cadastro", "Criando...", async ({ usuario, email, senha, senha2, apelido }) => {
  conferirUsuario(usuario);
  conferirEmail(email);
  conferirSenha("senha", senha);
  if (senha !== senha2) throw new ErroDeCampo("senha2", "As duas senhas estão diferentes.");
  const r = await api("cadastro", { usuario, email, senha, apelido });
  $("#conta-criada").textContent = r.usuario;
  $("#form-cadastro").hidden = $("#cadastro-aviso").hidden = true;
  $("#cadastro-pronto").hidden = false;
  $("#cadastro-pronto").focus();
});

/* ---------- doação ---------- */
let coinsPorReal = 1;
const SITUACAO = { aguardando: "esperando a equipe", confirmada: "confirmada", recusada: "não encontrada pela equipe" };
async function abrirDoar() {
  const aviso = $("#doar-aviso");
  aviso.hidden = true;
  try {
    const d = await api("doacao");
    coinsPorReal = d.coins_por_real;
    $("#doar-taxa").textContent = `Cada real vira ${plural(coinsPorReal, "Fenrir Coin", "Fenrir Coins")}.`;
    $("#pix-chave").textContent = d.chave;
    $("#pix-nome").textContent = d.nome ? `Em nome de ${d.nome}. Confira antes de pagar.` : "";
    $("#doar-aberto").hidden = !d.chave;
    if (!d.chave) { aviso.textContent = "A doação ainda não abriu. Volte em breve."; aviso.hidden = false; }
    await listarDoacoes();
  } catch (erro) {
    aviso.textContent = erro.message;
    aviso.hidden = false;
  }
}
async function listarDoacoes() {
  let minhas = [], dentro = true;
  try { minhas = await api("doacao/minhas"); } catch (erro) { if (erro.status !== 401) throw erro; dentro = false; }
  $("#form-doar").hidden = !dentro;
  $("#doar-entrar").hidden = dentro;
  $("#doar-minhas").hidden = !minhas.length;
  $("#doacoes").replaceChildren(...minhas.map((m) => el("li", `Nº ${m.id}: R$ ${numero(m.centavos / 100)}, ${SITUACAO[m.situacao]}${m.coins ? `, +${plural(m.coins, "Fenrir Coin", "Fenrir Coins")}` : ""}`)));
}
$("#d-reais").addEventListener("input", (ev) => {
  const reais = Math.floor(Number(ev.target.value));
  $("#d-ganho").textContent = reais >= 1 ? `Você recebe ${plural(reais * coinsPorReal, "Fenrir Coin", "Fenrir Coins")}.` : "Só reais inteiros.";
});
$("#pix-copiar").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#pix-chave").textContent); $("#pix-copiada").textContent = "Copiada."; }
  catch { $("#pix-copiada").textContent = "Não deu para copiar. Selecione a chave e copie."; }
});
formulario("#form-doar", "Avisando...", async ({ reais }) => {
  if (!/^\d+$/.test(reais) || reais < 1 || reais > 10000) throw new ErroDeCampo("reais", "Digite um valor inteiro de 1 a 10.000 reais.");
  const r = await api("doacao", { reais: Number(reais) });
  await listarDoacoes();
  return `Aviso nº ${r.numero} enviado. As Fenrir Coins entram quando a equipe confirmar.`;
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
$("#mandar").addEventListener("click", async (ev) => {
  const url = location.origin + "/#baixar";
  if (navigator.share) return navigator.share({ title: TITULO, url }).catch(() => {}); // fechou a janela de envio
  try { await navigator.clipboard.writeText(url); responder(ev.target, "Link copiado"); }
  catch { responder(ev.target, "Copie da barra de endereço"); }
});

navegar(false);
