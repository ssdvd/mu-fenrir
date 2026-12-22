// Tudo que vem do servidor entra por textContent, nunca por innerHTML: nome de personagem é texto de jogador.
const $ = (s) => document.querySelector(s);
const el = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto !== undefined && texto !== null) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};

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
const aoAbrir = { inicio: abrirInicio, rankings: () => abrirRanking("nivel"), conta: abrirConta };

function navegar(foco) {
  const pedida = location.hash.slice(1);
  if (pedida === "conteudo") return;
  const nome = paginas.some((p) => p.dataset.pagina === pedida) ? pedida : "inicio";
  paginas.forEach((p) => { p.hidden = p.dataset.pagina !== nome; });
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + nome) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (foco) { window.scrollTo(0, 0); $("#conteudo").focus({ preventScroll: true }); }
  aoAbrir[nome]?.();
}
window.addEventListener("hashchange", () => navegar(true));

/* ---------- início ---------- */
function desenharParede(online) {
  const parede = $("#parede");
  const colunas = getComputedStyle(parede).gridTemplateColumns.split(" ").length;
  const total = Math.max(colunas * 2, Math.ceil(Math.min(online, 240) / colunas) * colunas);
  parede.replaceChildren(...Array.from({ length: total }, (_, i) => {
    const n = el("div", undefined, "nicho");
    // Espalha as chamas pela parede em vez de encher da esquerda para a direita.
    n.dataset.ordem = (i * 2654435761 % 4294967296) / 4294967296;
    return n;
  }));
  [...parede.children].sort((a, b) => a.dataset.ordem - b.dataset.ordem).slice(0, online).forEach((n, i) => {
    n.classList.add("aceso");
    n.style.setProperty("--i", Math.min(i, 40));
  });
}

async function abrirInicio() {
  const e = await api("estado").catch(() => ({ no_ar: false, online: 0 }));
  desenharParede(e.online);
  $("#estado").textContent = !e.no_ar ? "O servidor está iniciando ou em manutenção. Volte em alguns minutos."
    : e.online === 0 ? "A muralha está apagada. Entre e acenda a primeira."
    : e.online === 1 ? "1 jogador online agora." : `${e.online} jogadores online agora.`;
  if (e.no_ar) {
    $("#f-exp").textContent = e.experiencia.toLocaleString("pt-BR") + "x";
    $("#f-nivel").textContent = e.nivel_maximo;
    $("#f-servidores").textContent = e.nomes || e.servidores;
    $("#f-contas").textContent = e.contas.toLocaleString("pt-BR");
  }
  const lideres = await api("ranking/nivel").catch(() => []);
  $("#lideres").replaceChildren(...(lideres.length ? lideres.slice(0, 5).map((p) => {
    const li = el("li", p.nome);
    li.append(el("span", `nível ${p.nivel}` + (p.resets ? `, ${p.resets} resets` : "")));
    return li;
  }) : [el("li", "Ninguém ainda. O primeiro lugar está livre.", "vazio")]));
}

/* ---------- tabelas ---------- */
const TABELAS = {
  nivel: [["#"], ["Personagem", "nome"], ["Classe", "classe"], ["Nível", "nivel", 1], ["Master", "master", 1], ["Resets", "resets", 1], ["Guilda", "guilda"]],
  pk: [["#"], ["Personagem", "nome"], ["Classe", "classe"], ["Nível", "nivel", 1], ["Abates", "pk", 1], ["Guilda", "guilda"]],
  guildas: [["#"], ["Guilda", "nome"], ["Pontos", "pontos", 1], ["Membros", "membros", 1]],
  personagens: [["Personagem", "nome"], ["Classe", "classe"], ["Nível", "nivel", 1], ["Master", "master", 1], ["Resets", "resets", 1], ["Abates", "pk", 1], ["Mapa", "mapa"]],
};

function preencher(tabela, tipo, linhas, vazio) {
  const colunas = TABELAS[tipo];
  const cabeca = el("tr");
  colunas.forEach(([titulo, , num]) => { const th = el("th", titulo, num ? "num" : ""); th.scope = "col"; cabeca.append(th); });
  tabela.tHead.replaceChildren(cabeca);
  const corpo = linhas.map((l, i) => {
    const tr = el("tr");
    colunas.forEach(([, campo, num]) => tr.append(el("td", campo ? (num ? l[campo].toLocaleString("pt-BR") : l[campo] ?? "") : i + 1, num ? "num" : "")));
    return tr;
  });
  if (!corpo.length) {
    const tr = el("tr"), td = el("td", vazio, "vazio");
    td.colSpan = colunas.length;
    tr.append(td);
    corpo.push(tr);
  }
  tabela.tBodies[0].replaceChildren(...corpo);
}

const VAZIOS = {
  nivel: "Ninguém no ranking ainda. Crie um personagem e assuma o primeiro lugar.",
  pk: "Nenhum abate entre jogadores até agora.",
  guildas: "Nenhuma guilda criada ainda..",
};

async function abrirRanking(tipo) {
  document.querySelectorAll("[data-ranking]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.ranking === tipo));
  try {
    preencher($("#tabela"), tipo, await api("ranking/" + tipo), VAZIOS[tipo]);
  } catch (erro) {
    preencher($("#tabela"), tipo, [], erro.message);
  }
}
document.querySelectorAll("[data-ranking]").forEach((b) => b.addEventListener("click", () => abrirRanking(b.dataset.ranking)));

/* ---------- formulários ---------- */
function formulario(id, enviar) {
  const form = $(id), aviso = form.querySelector(".aviso"), botao = form.querySelector("button");
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    aviso.className = "aviso";
    aviso.textContent = "";
    botao.disabled = true;
    try {
      const certo = await enviar(Object.fromEntries(new FormData(form)));
      form.reset();
      if (certo) { aviso.classList.add("certo"); aviso.textContent = certo; }
    } catch (erro) {
      aviso.textContent = erro.message;
    } finally {
      botao.disabled = false;
    }
  });
}

formulario("#form-cadastro", async ({ usuario, senha, senha2, apelido }) => {
  if (senha !== senha2) throw new Error("As duas senhas estão diferentes.");
  const r = await api("cadastro", { usuario, senha, apelido });
  return `Conta ${r.usuario} criada. Agora baixe o jogo e entre com ela.`;
});

formulario("#form-entrar", async ({ usuario, senha }) => {
  await api("entrar", { usuario, senha });
  await abrirConta();
});

formulario("#form-senha", async ({ atual, nova, nova2 }) => {
  if (nova !== nova2) throw new Error("As duas senhas novas estão diferentes.");
  await api("senha", { atual, nova });
  return "Senha trocada. Use a nova no jogo e aqui.";
});

async function abrirConta() {
  let conta = null;
  try { conta = await api("conta"); } catch (erro) { if (erro.status !== 401) $("#form-entrar .aviso").textContent = erro.message; }
  $("#conta-fora").hidden = !!conta;
  $("#conta-dentro").hidden = !conta;
  if (conta) {
    $("#conta-nome").textContent = conta.usuario;
    preencher($("#personagens"), "personagens", conta.personagens, "Você ainda não tem personagens. Crie o primeiro dentro do jogo.");
  }
}
$("#sair").addEventListener("click", async () => { await api("sair", {}).catch(() => {}); abrirConta(); });

$("#copiar").addEventListener("click", async (ev) => {
  try { await navigator.clipboard.writeText($("#comando").textContent); ev.target.textContent = "Copiado"; }
  catch { getSelection().selectAllChildren($("#comando")); ev.target.textContent = "Selecionado"; }
  setTimeout(() => { ev.target.textContent = "Copiar"; }, 2000);
});

navegar(false);
