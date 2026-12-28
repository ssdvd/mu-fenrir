// A tela da equipe. Quem confere os campos é o banco (publico/backup/noticias.sql): aqui só se mostra a resposta.
const $ = (s) => document.querySelector(s);
const el = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto !== undefined && texto !== null) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};
const TIPOS = { atualizacao: "Atualização", evento: "Evento", aviso: "Aviso" };
const form = $("#form"), aviso = $("#aviso");
let noticias = [], aberta = null, salvo = "";

async function pedir(caminho, dados) {
  let r;
  try {
    r = await fetch("/noticias/" + caminho, dados === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dados) });
  } catch {
    throw new Error("Sem conexão com o painel. Confira se o Tailscale está ligado.");
  }
  // Sem login, o painel manda para a página de entrada em vez de responder.
  if (r.redirected || r.status === 401) throw new Error("Sua entrada no painel venceu. Abra o painel em outra aba, entre e tente de novo. O que você escreveu continua aqui.");
  if (r.status === 403) throw new Error("Seu usuário do painel não tem permissão para isto.");
  const corpo = await r.json().catch(() => null);
  if (!r.ok) throw new Error(corpo?.erro || "Não deu certo. Tente de novo.");
  return corpo;
}

// O campo de data usa a hora do computador; o banco guarda com o fuso.
const paraCampo = (iso) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
};
const doCampo = (valor) => (valor ? new Date(valor).toISOString() : null);
const quando = (iso) => new Date(iso).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });

const campos = () => ({
  tipo: form.tipo.value, titulo: form.titulo.value, resumo: form.resumo.value, texto: form.texto.value, arte: form.arte.value,
  fixada: form.fixada.checked, inicio: doCampo(form.inicio.value), fim: doCampo(form.fim.value),
});
const mudou = () => JSON.stringify(campos()) !== salvo;

function previa() {
  const c = campos();
  $("#datas").hidden = c.tipo !== "evento";
  $("#p-tipo").textContent = TIPOS[c.tipo];
  $("#p-tipo").dataset.tipo = c.tipo;
  $("#p-arte").dataset.arte = c.arte;
  $("#p-titulo").textContent = c.titulo || "Título";
  $("#p-resumo").textContent = c.resumo || "Resumo";
  $("#p-texto").replaceChildren(...escrever(c.texto || "O texto aparece aqui."));
}

function abrir(n) {
  aberta = n;
  form.tipo.value = n?.tipo || "evento";
  form.titulo.value = n?.titulo || "";
  form.resumo.value = n?.resumo || "";
  form.texto.value = n?.texto || "";
  form.arte.value = n?.arte || "lamina";
  form.fixada.checked = !!n?.fixada;
  form.inicio.value = paraCampo(n?.inicio);
  form.fim.value = paraCampo(n?.fim);
  salvo = JSON.stringify(campos());
  const noAr = !!n?.publicada, situacao = $("#situacao");
  situacao.className = noAr ? "situacao no-ar" : "situacao";
  situacao.textContent = noAr ? `No ar desde ${quando(n.publicada)}. Última mudança de ${n.autor}, em ${quando(n.alterada)}.`
    : n ? `Rascunho de ${n.autor}, salvo em ${quando(n.alterada)}. Não aparece no site.` : "Notícia nova. Só aparece no site quando você publicar.";
  $("#publicar").textContent = noAr ? "Salvar mudanças" : "Publicar no site";
  $("#rascunho").textContent = noAr ? "Tirar do ar" : "Salvar rascunho";
  $("#apagar").hidden = !n;
  dizer("");
  listar();
  previa();
}

function dizer(texto, certo) {
  aviso.className = certo ? "aviso certo" : "aviso";
  aviso.textContent = texto;
}

function listar() {
  $("#lista").replaceChildren(...noticias.map((n) => {
    const li = el("li"), b = el("button", n.titulo);
    b.type = "button";
    b.setAttribute("aria-current", String(n.id === aberta?.id));
    b.append(el("small", `${TIPOS[n.tipo]}, ${n.publicada ? "no ar" : "rascunho"}${n.fixada ? ", fixada" : ""}`, n.publicada ? "no-ar" : ""));
    b.addEventListener("click", () => { if (podeSair()) abrir(n); });
    li.append(b);
    return li;
  }));
  $("#lista-recado").textContent = noticias.length ? "" : "Nenhuma notícia escrita ainda.";
}
const podeSair = () => !mudou() || confirm("O que você mudou não foi salvo. Sair mesmo assim?");

async function carregar(id) {
  noticias = await pedir("lista");
  abrir(noticias.find((n) => n.id === id) || null);
}

async function agir(feito, fazer) {
  const botoes = document.querySelectorAll("button");
  botoes.forEach((b) => { b.disabled = true; });
  dizer("");
  try {
    await carregar(await fazer());
    dizer(feito, true);
  } catch (erro) {
    dizer(erro.message);
  } finally {
    botoes.forEach((b) => { b.disabled = false; });
  }
}
const salvar = (noAr) => pedir("salvar" + (aberta ? "/" + aberta.id : ""), { ...campos(), no_ar: noAr });

form.addEventListener("submit", (e) => {
  e.preventDefault();
  agir(aberta?.publicada ? "Mudanças salvas. O site mostra em até 15 segundos." : "Publicada. O site mostra em até 15 segundos.", () => salvar(true));
});
$("#rascunho").addEventListener("click", () => agir(aberta?.publicada ? "Fora do ar. Ela continua aqui como rascunho." : "Rascunho salvo.", () => salvar(false)));
$("#apagar").addEventListener("click", () => $("#confirmar").showModal());
$("#apagar-nao").addEventListener("click", () => $("#confirmar").close());
$("#apagar-sim").addEventListener("click", () => {
  $("#confirmar").close();
  agir("Notícia apagada.", async () => { await pedir("apagar", aberta.id); });
});
$("#nova").addEventListener("click", () => { if (podeSair()) { abrir(null); form.titulo.focus(); } });
form.addEventListener("input", previa);
window.addEventListener("beforeunload", (e) => { if (mudou()) e.preventDefault(); });

abrir(null);
$("#lista-recado").textContent = "Buscando as notícias...";
carregar().catch((erro) => { $("#lista-recado").textContent = erro.message; });
