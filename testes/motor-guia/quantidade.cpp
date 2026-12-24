// Compra em quantidade (loja, tecla X) no RmlUi do jogo: digita, clica nos atalhos e confere qual opção a tela escolhe e o que o campo mostra.
// Uso: quantidade.exe <pasta com igs_buy_select.rml e quantidade.rcss> <pasta RmlUi do cliente> <total de opções>
#define main guia
#include "guia.cpp"
#undef main
#include <RmlUi/Core/Elements/ElementFormControlInput.h>
struct Opcao { String name; bool selected; };
struct Botao { String label; bool enabled; };

int main(int, char** a) {
	setvbuf(stdout, nullptr, _IONBF, 0);
	raiz = a[1]; base = a[2];
	const int total = atoi(a[3]);
	Sis s; Arq f; Des r; Letra l;
	SetSystemInterface(&s); SetFileInterface(&f); SetRenderInterface(&r); SetFontEngineInterface(&l); Initialise();
	StyleSheetSpecification::RegisterProperty("click-sound", "none", true, true).AddParser("string");
	int falhas = 0;
	auto confere = [&](bool certo, const String& m) { if (!certo) { falhas++; printf("FALHA %s\n", m.c_str()); } };
	for (float esc : {1.f, 2.25f}) for (int opcoes : {total, 3}) {
		Context* x = CreateContext("q" + std::to_string(esc) + std::to_string(opcoes), {int(640 * esc), int(480 * esc)});
		float px = 10 * esc; int linha = opcoes - 1;  // o jogo começa na última, que é a de uma unidade
		String titulo = "Loja", nome = "Caixa de Kundun +5", preco;
		std::vector<Opcao> lista; std::vector<Botao> botoes{{"Comprar", true}, {"Presente", false}, {"Cancelar", true}};
		std::vector<String> descricao{"uma linha"}, depurar;
		auto c = x->CreateDataModel("igs_buy_select");
		auto h = c.RegisterStruct<Opcao>(); h.RegisterMember("name", &Opcao::name); h.RegisterMember("selected", &Opcao::selected);
		auto b = c.RegisterStruct<Botao>(); b.RegisterMember("label", &Botao::label); b.RegisterMember("enabled", &Botao::enabled);
		c.RegisterArray<std::vector<Opcao>>(); c.RegisterArray<std::vector<Botao>>(); c.RegisterArray<std::vector<String>>();
		c.Bind("text_px", &px); c.Bind("title", &titulo); c.Bind("name", &nome); c.Bind("price", &preco); c.Bind("options", &lista);
		c.Bind("buttons", &botoes); c.Bind("description_lines", &descricao); c.Bind("debug_lines", &depurar);
		c.BindEventCallback("igs_dialog_button", [](DataModelHandle, Event&, const VariantList&) {});
		c.BindEventCallback("igs_select_option", [&](DataModelHandle, Event&, const VariantList& v) { int n = v.size() == 1 ? v[0].Get<int>(-1) : -1; if (n >= 0 && n < opcoes) linha = n; });
		auto modelo = c.GetModelHandle();
		int antes = -1;
		auto quadro = [&] {  // o que o jogo faz a cada quadro (SyncRmlModel): só avisa a tela do que mudou
			if (antes == linha) { x->Update(); x->Render(); return; }
			antes = linha; lista.clear();
			for (int i = 0; i < opcoes; i++) lista.push_back({"opcao", i == linha});
			preco = std::to_string(3200 * (opcoes - linha));
			for (int i = int(preco.size()) - 3; i > 0; i -= 3) preco.insert(i, ",");  // como o jogo escreve
			preco += " Pontos Goblin";
			modelo.DirtyVariable("options"); modelo.DirtyVariable("price"); x->Update(); x->Render();
		};
		quadro();
		auto* d = x->LoadDocument("igs_buy_select.rml");
		if (!d) return 2;
		d->SetProperty("--ui-scale", std::to_string(esc)); d->SetProperty("--hud-scale", std::to_string(esc)); d->SetProperty("--root-scale", std::to_string(esc));
		d->Show(); quadro(); quadro();
		auto *painel = d->QuerySelector(".qt-quadro"), *opcoes_velhas = d->GetElementById("igs_option_list");
		if (opcoes == 3) {
			confere(!painel || !painel->IsVisible(true), "o campo apareceu em item com três preços");
			confere(opcoes_velhas->IsVisible(true), "a lista de preços sumiu dos selos");
			RemoveContext(x->GetName()); continue;
		}
		confere(painel && painel->IsVisible(true) && !opcoes_velhas->IsVisible(true), "o campo não tomou o lugar da lista");
		auto* campo = rmlui_dynamic_cast<ElementFormControlInput*>(d->QuerySelector(".qt-campo"));
		auto estado = [&](const String& q, int quer, const String& texto) {
			quadro(); quadro();
			confere(opcoes - linha == quer && campo->GetValue() == texto, q + ": escolheu " + std::to_string(opcoes - linha) + " e mostra '" + campo->GetValue() + "'");
		};
		auto digitar = [&](const String& t) { campo->Focus(); campo->SetSelectionRange(0, 99); x->ProcessKeyDown(Input::KI_BACK, 0); quadro(); for (char k : t) { x->ProcessTextInput(k); quadro(); } };
		estado("ao abrir", 1, "1");
		digitar("37"); estado("37", 37, "37");
		digitar("999"); estado("999", total, std::to_string(total));
		digitar("5"); estado("5", 5, "5");
		digitar("0"); estado("zero não muda a escolha", 5, "0");
		digitar("ab"); confere(opcoes - linha == 5, "letra mudou a escolha");
		digitar("12"); estado("12", 12, "12");
		int quantos[] = {1, 10, 64, total};
		for (int i = 3; i >= 0; i--) {
			d->QuerySelector(".qt-" + std::to_string(i))->Click();
			estado("atalho " + std::to_string(i), quantos[i], std::to_string(quantos[i]));
		}
		ElementList textos; d->GetElementsByClassName(textos, "sharp-text");
		int vistos = 0;
		for (auto* e : textos) if (e->IsVisible(true)) vistos++;
		printf("escala %.2f: %d textos à vista\n", esc, vistos);
		RemoveContext(x->GetName());
	}
	printf("avisos %d, falhas %d\n", erros, falhas);
	Shutdown();
	return falhas + erros ? 1 : 0;
}
