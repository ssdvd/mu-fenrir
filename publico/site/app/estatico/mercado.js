// Mercado: vitrine, venda, banco de joias e Fenrir Coins. Usa as ajudas do site.js ($, el, api, numero, plural, recado, atalho).
// O preço e o saldo que valem são os do banco de dados; aqui é só tela.
(() => {
  const MOEDAS = [["bencao", "Joia da Bênção", "Joias da Bênção"], ["alma", "Joia da Alma", "Joias da Alma"], ["coins", "Fenrir Coin", "Fenrir Coins"]];
  const TIPOS = { deposito: "Depósito", saque: "Saque para o jogo", compra: "Compra", venda: "Venda", premio: "Prêmio da equipe", doacao: "Doação", troca: "Loja do jogo" };
  const aviso = $("#mercado-aviso"), janela = $("#janela"), formJanela = $("#janela-form"), filtros = $("#filtros");
  let nomes = {}; // nome de cada item em português, como no jogo, por grupo-número
  let aba = "vitrine", vitrine = [], conta = null, confirmar = null, carga = Promise.resolve();

  function desenho(id, classe) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), u = document.createElementNS("http://www.w3.org/2000/svg", "use");
    s.setAttribute("aria-hidden", "true");
    if (classe) s.setAttribute("class", classe);
    u.setAttribute("href", "#" + id);
    s.append(u);
    return s;
  }
  // Imagens feitas dos modelos do jogo por docs/design/gerar-itens.py.
  function figura(chave, lado, classe) {
    const i = el("img", null, classe);
    i.alt = "";
    i.width = i.height = lado;
    i.loading = "lazy";
    i.addEventListener("error", () => i.replaceWith(desenho("g-outro", classe)));
    i.src = `/itens/${chave}.webp?v=6`;
    return i;
  }
  const moeda = (m) => m === "coins" ? desenho("m-coins", "moeda") : figura(m === "bencao" ? "14-13" : "14-14", 24, "moeda");
  function botao(texto, acao, vazado) {
    const b = el("button", texto, vazado ? "botao vazado" : "botao");
    b.type = "button";
    b.addEventListener("click", () => acao(b));
    return b;
  }
  function acoes(...botoes) {
    const p = el("p", null, "acoes");
    p.append(...botoes.filter(Boolean));
    return p;
  }
  function quando(texto) {
    const min = Math.max(0, Math.floor((Date.now() - new Date(texto)) / 60_000));
    if (min < 1) return "agora";
    if (min < 60) return `há ${min} min`;
    if (min < 1440) return `há ${Math.floor(min / 60)} h`;
    return "há " + plural(Math.floor(min / 1440), "dia", "dias");
  }
  // sinal: no extrato, mostra + e -.
  function preco(v, sinal) {
    const p = el("p", null, "preco");
    MOEDAS.filter(([m]) => v[m]).forEach(([m, um, varios]) => {
      const s = el("span");
      s.append(moeda(m), (sinal && v[m] > 0 ? "+" : "") + numero(v[m]) + " " + (m === "coins" ? (Math.abs(v[m]) === 1 ? "Coin" : "Coins") : m === "bencao" ? "Bênção" : "Alma"));
      s.title = Math.abs(v[m]) === 1 ? um : varios;
      p.append(s);
    });
    return p;
  }
  const chaveDe = (d) => `${d.grupo}-${d.numero}`;
  const nomeDe = (d) => {
    const nome = nomes[chaveDe(d)] || d.nome;
    return nome + (d.conjunto ? " " + d.conjunto : "") + (d.excelentes.length ? (/^(Calças|Luvas|Botas|Asas) /.test(nome) ? " Excelentes" : " Excelente") : "");
  };

  function detalhes(d) {
    return [
      d.pacote && `Pacote com ${d.pacote}`,
      d.quantidade && `Pilha com ${d.quantidade}`,
      d.fenrir && `Fenrir ${d.fenrir}`,
      ...d.excelentes, ...d.asa,
      d.adicional && `Adicional ${d.adicional}`,
      [d.sorte && "Sorte", d.habilidade && "Habilidade"].filter(Boolean).join(" e "),
      d.harmonia && "Opção de Harmonia", d.guardiao && "Opção do Guardião",
      d.sockets && `${plural(d.sockets, "encaixe", "encaixes")}, ${d.sockets_usados} em uso`,
    ].filter(Boolean);
  }
  function peca(d, ...resto) {
    const li = el("li", null, "peca" + (d.conjunto ? " antigo" : d.excelentes.length ? " excelente" : "")), cabeca = el("header"), h = el("h3", nomeDe(d)), lista = el("ul");
    if (d.nivel && !d.pacote) h.append(" ", el("span", "+" + d.nivel));
    cabeca.append(figura(chaveDe(d), 80), h);
    lista.append(...detalhes(d).map((t) => el("li", t)));
    li.append(cabeca, lista, ...resto);
    return li;
  }

  function avisar(texto, certo) {
    aviso.className = certo ? "aviso certo" : "aviso";
    aviso.textContent = texto;
    if (texto) aviso.scrollIntoView({ block: "nearest" });
  }

  /* ---------- janela de confirmação ---------- */
  function abrirJanela({ titulo, sim, corpo = [], comPreco, comPin, enviar }) {
    formJanela.reset();
    formJanela.querySelector(".aviso").textContent = "";
    $("#janela-titulo").textContent = titulo;
    $("#janela-corpo").replaceChildren(...corpo);
    $("#janela-preco").hidden = !comPreco;
    $("#janela-pin").hidden = !comPin;
    $("#janela-sim").textContent = sim;
    confirmar = enviar;
    janela.showModal();
  }
  const inteiro = (texto) => {
    const n = Number(texto || 0);
    if (!Number.isInteger(n) || n < 0) throw new Error("Use só números inteiros.");
    return n;
  };
  formJanela.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const sim = $("#janela-sim"), erro = formJanela.querySelector(".aviso");
    if (sim.getAttribute("aria-busy")) return;
    sim.setAttribute("aria-busy", "true");
    erro.textContent = "";
    try {
      const f = new FormData(formJanela), valores = { pin: f.get("pin") };
      MOEDAS.forEach(([m]) => { valores[m] = inteiro(f.get(m)); });
      const certo = await confirmar(valores);
      janela.close();
      await atualizar();
      avisar(certo, true);
    } catch (e) {
      erro.textContent = e.message;
    } finally {
      sim.removeAttribute("aria-busy");
    }
  });
  $("#janela-nao").addEventListener("click", () => janela.close());

  async function fazer(b, caminho, dados, certo) {
    if (b.getAttribute("aria-busy")) return;
    b.setAttribute("aria-busy", "true");
    avisar("");
    try {
      await api("mercado/" + caminho, dados);
      await atualizar();
      avisar(certo, true);
    } catch (e) { avisar(e.message); } finally { b.removeAttribute("aria-busy"); }
  }

  /* ---------- partes ---------- */
  function mostrarCarteira() {
    const alvo = $("#carteira");
    if (!conta) {
      alvo.replaceChildren(el("p", "Entre com a conta do jogo para comprar, vender e ver as suas joias."), atalho("Entrar", "#conta"));
      return;
    }
    alvo.replaceChildren(...MOEDAS.map(([m, , varios]) => {
      const d = el("div"), b = el("b");
      b.append(moeda(m), numero(conta.carteira[m]));
      d.append(b, el("span", varios));
      return d;
    }));
  }

  const joias = (v) => v.bencao + v.alma;
  const ORDENS = {
    novos: (a, b) => b.id - a.id,
    baratos: (a, b) => joias(a) - joias(b) || a.coins - b.coins,
    caros: (a, b) => joias(b) - joias(a) || b.coins - a.coins,
    nivel: (a, b) => b.dados.nivel - a.dados.nivel || b.id - a.id,
  };
  const simples = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

  function mostrarVitrine() {
    const f = Object.fromEntries(new FormData(filtros)), busca = simples(f.busca.trim());
    const cabe = filtros.elements.cabe;
    cabe.disabled = !conta;
    const lista = vitrine.filter((v) => (!busca || simples(`${nomeDe(v.dados)} ${v.dados.nome} ${v.vendedor}`).includes(busca))
      && (!f.tipo || v.dados.categoria === f.tipo) && v.dados.nivel >= Number(f.nivel)
      && (!f.excelente || v.dados.excelentes.length) && (!f.sorte || v.dados.sorte)
      && (!f.cabe || !conta || MOEDAS.every(([m]) => v[m] <= conta.carteira[m]))).sort(ORDENS[f.ordem]);
    $("#vitrine-conta").textContent = vitrine.length ? `${plural(lista.length, "item", "itens")} à venda` : "";
    $("#vitrine").replaceChildren(...lista.map((v) => {
      const meu = conta?.vendas.some((x) => x.id === v.id && x.estado === "aberto");
      return peca(v.dados, preco(v), el("p", `${v.vendedor}, ${quando(v.criado)}`, "quem"),
        acoes(meu ? el("span", "Seu anúncio") : botao("Comprar", () => comprar(v))));
    }));
    const alvo = $("#vitrine-recado");
    if (lista.length) recado(alvo);
    else if (vitrine.length) recado(alvo, "Nenhum item com esses filtros", "Tire algum filtro para ver mais.", botao("Limpar filtros", () => { filtros.reset(); mostrarVitrine(); }));
    else recado(alvo, "A praça está vazia", "Ainda não há nada à venda. O primeiro anúncio pode ser o seu.", botao("Vender um item", () => trocarAba("vender")));
  }

  function comprar(v) {
    if (!conta) { location.hash = "#conta"; return; }
    const falta = MOEDAS.filter(([m]) => v[m] > conta.carteira[m]);
    if (falta.length) {
      avisar("Seu saldo não chega para este item. " + (falta.some(([m]) => m !== "coins") ? "Deposite joias na aba Banco." : "Consiga Fenrir Coins na página Doar ou nos eventos da equipe."));
      return;
    }
    abrirJanela({
      titulo: "Comprar este item?", sim: "Comprar", corpo: [peca(v.dados, preco(v)), el("p", "O item fica guardado no site, na aba Vender, até você levar para o jogo.")],
      enviar: async () => {
        await api("mercado/comprar", { anuncio: v.id, bencao: v.bencao, alma: v.alma, coins: v.coins });
        return `${nomeDe(v.dados)} é seu. Está guardado no site, na aba Vender.`;
      },
    });
  }

  function vender(i) {
    const doBau = i.lugar === "bau";
    abrirJanela({
      titulo: "Colocar à venda", sim: "Anunciar", corpo: [peca(i.dados)], comPreco: true, comPin: doBau && conta.carteira.tem_pin,
      enviar: async ({ pin, ...valor }) => {
        if (!valor.bencao && !valor.alma && !valor.coins) throw new Error("Preencha o preço em pelo menos uma moeda.");
        await api(doBau ? "mercado/vender" : "mercado/anunciar", { item: i.id, ...valor, ...(doBau ? { pin } : {}) });
        return `${nomeDe(i.dados)} está à venda.`;
      },
    });
  }

  function mostrarItens() {
    const vazio = (t) => [el("li", t, "recado")];
    const bau = conta.itens.filter((i) => i.lugar === "bau" && !joias(i)), guardados = conta.itens.filter((i) => i.lugar === "guardado");
    $("#itens-bau").replaceChildren(...(bau.length ? bau.map((i) => peca(i.dados, i.recusa ? el("p", i.recusa, "quem") : acoes(botao("Vender", () => vender(i))))) : vazio("Nenhum item no baú. No jogo, guarde no baú o que quer vender e saia.")));
    $("#itens-guardados").replaceChildren(...(guardados.length ? guardados.map((i) => peca(i.dados, acoes(botao("Vender", () => vender(i)),
      botao("Levar para o jogo", (b) => fazer(b, "sacar-item", { item: i.id }, `${nomeDe(i.dados)} está no baú do jogo.`), true)))) : vazio("Nada guardado no site.")));
  }

  function linha(titulo, detalhe, ...lado) {
    const li = el("li"), d = el("div"), l = el("div");
    d.append(el("b", titulo), el("small", detalhe));
    l.append(...lado.filter(Boolean));
    li.append(d, l);
    return li;
  }
  function listar(id, linhas, vazio) { $(id).replaceChildren(...(linhas.length ? linhas : [el("li", vazio, "recado")])); }

  function mostrarVendas() {
    listar("#vendas", conta.vendas.map((v) => linha(nomeDe(v.dados) + (v.dados.nivel && !v.dados.pacote ? " +" + v.dados.nivel : ""),
      v.estado === "vendido" ? `Vendido para ${v.comprador}, ${quando(v.fechado)}` : v.estado === "cancelado" ? `Retirado da venda ${quando(v.fechado)}` : `À venda ${quando(v.criado)}`,
      preco(v), v.estado === "aberto" && acoes(botao("Tirar da venda", (b) => fazer(b, "cancelar", { anuncio: v.id }, "Item fora da venda. Está guardado no site, na aba Vender."), true)))),
    "Você ainda não vendeu nada.");
  }

  function mostrarBanco() {
    const noBau = conta.itens.filter((i) => i.lugar === "bau" && joias(i)), soma = (m) => noBau.reduce((t, i) => t + i[m], 0);
    $("#banco-bau").textContent = noBau.length ? `No baú do jogo: ${numero(soma("bencao"))} da Bênção e ${numero(soma("alma"))} da Alma, contando os pacotes. Saia do jogo antes.`
      : "Nenhuma Joia da Bênção ou da Alma no baú do jogo. Guarde as joias no baú e saia do jogo.";
    $("#depositar").hidden = !noBau.length;
    listar("#extrato", conta.extrato.map((e) => linha(TIPOS[e.tipo] + (e.item ? `: ${nomeDe(e.item)}` : e.detalhe ? `: ${e.detalhe}` : ""), quando(e.quando), preco(e, true))), "Nada por aqui ainda.");
  }
  $("#depositar").addEventListener("click", (ev) => {
    const itens = conta.itens.filter((i) => i.lugar === "bau" && joias(i)).map((i) => i.id);
    if (!conta.carteira.tem_pin) { fazer(ev.currentTarget, "guardar", { itens }, "Joias no banco."); return; }
    abrirJanela({ titulo: "Depositar as joias", sim: "Depositar", comPin: true, enviar: async ({ pin }) => { await api("mercado/guardar", { itens, pin }); return "Joias no banco."; } });
  });
  $("#form-sacar").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.currentTarget, erro = form.querySelector(".aviso"), f = new FormData(form);
    erro.textContent = "";
    try {
      const pedido = { bencao: inteiro(f.get("bencao")), alma: inteiro(f.get("alma")) };
      if (!joias(pedido)) throw new Error("Diga quantas joias quer sacar.");
      await fazer(form.querySelector("[type=submit]"), "sacar-joias", pedido, "Joias no baú do jogo.");
      form.reset();
    } catch (e) { erro.textContent = e.message; }
  });

  /* ---------- navegação ---------- */
  function mostrar() {
    document.querySelectorAll("[data-aba]").forEach((b) => {
      b.setAttribute("aria-pressed", b.dataset.aba === aba);
    });
    document.querySelectorAll("[data-parte]").forEach((p) => { p.hidden = p.dataset.parte !== aba; });
    mostrarCarteira();
    ({ vitrine: mostrarVitrine, vender: mostrarItens, vendas: mostrarVendas, banco: mostrarBanco })[aba]();
  }
  async function trocarAba(nova) {
    await carga.catch(() => {}); // clique antes de a conta chegar não pode parecer falta de login
    if (nova !== "vitrine" && !conta) { location.hash = "#conta"; return; }
    aba = nova;
    avisar("");
    mostrar();
  }
  document.querySelectorAll("[data-aba]").forEach((b) => b.addEventListener("click", () => trocarAba(b.dataset.aba)));
  filtros.addEventListener("input", mostrarVitrine);
  filtros.addEventListener("submit", (ev) => ev.preventDefault());

  const lerNomes = () => Object.keys(nomes).length ? nomes : fetch("/itens/itens.json?v=6").then((r) => r.json()).catch(() => ({})); // sem ela, vale o nome do banco
  // Na página inicial, os anúncios mais novos. Sem anúncio ou sem resposta, o bloco não aparece.
  async function mostrarDestaques() {
    const bloco = $("#destaques");
    try {
      const [praca, traduzidos] = await Promise.all([api("mercado"), lerNomes()]);
      nomes = traduzidos;
      const novos = [...praca.itens].sort(ORDENS.novos).slice(0, 5);
      $("#destaques-lista").replaceChildren(...novos.map((v) => {
        const li = peca(v.dados, preco(v)), a = el("a", null, li.className);
        li.className = "";
        li.querySelector("ul").remove();
        a.href = "#mercado";
        a.append(...li.childNodes);
        li.append(a);
        return li;
      }));
      bloco.hidden = !novos.length;
    } catch { bloco.hidden = true; }
  }

  async function atualizar() {
    const [praca, minha, traduzidos] = await Promise.all([api("mercado"), api("mercado/conta").catch((e) => { if (e.status === 401) return null; throw e; }), lerNomes()]);
    nomes = traduzidos;
    vitrine = praca.itens;
    conta = minha;
    if (!conta) aba = "vitrine";
    mostrar();
  }
  async function abrirMercado() {
    avisar("");
    try { await (carga = atualizar()); } catch (e) {
      $("#vitrine").replaceChildren();
      recado($("#vitrine-recado"), "O mercado não carregou", e.message, botao("Tentar de novo", abrirMercado));
    }
  }
  aoAbrir.mercado = abrirMercado;
  aoAbrir.inicio = () => { abrirInicio(); mostrarDestaques(); };
  if (atual === "mercado") abrirMercado();
  if (atual === "inicio") mostrarDestaques();
})();
