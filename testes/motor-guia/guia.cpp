// Carrega o guia (tecla F1) no RmlUi, o motor de telas do jogo, na mesma versão dele, sem desenhar nada, e clica em todas as abas.
// Uso: guia.exe <pasta com help_window.rml e .rcss> <pasta RmlUi do cliente>. Precisa de larguras.txt na pasta atual (veja rodar.sh).
#include <RmlUi/Core.h>
#include <RmlUi/Core/ElementText.h>
#include <RmlUi/Core/StyleSheetSpecification.h>
#include <vector>
#include <fstream>
#include <sstream>
#include <regex>
#include <map>
#include <set>
#include <chrono>
#include <cmath>
#include <cstring>
#include <cstdio>
using namespace Rml;
static String raiz, base;
static int erros = 0;
struct Sis : SystemInterface {
	double GetElapsedTime() override { return 0; }
	bool LogMessage(Log::Type t, const String& m) override {
		// Estes dois são do teste: o jogo define a escala antes de mostrar a tela, e o token trocado por cor aqui estraga uma borda do base.rcss.
		if (m.find("--ui-scale") != String::npos || m.find("--root-scale") != String::npos || m.find("base.rcss") != String::npos) return true;
		if (t <= Log::LT_WARNING && erros++ < 15) printf("AVISO %s\n", m.c_str());
		return true;
	}
};
struct Arq : FileInterface {
	struct F { String d; size_t p = 0; };
	FileHandle Open(const String& n) override {
		String b = n.substr(n.find_last_of("/\\") + 1);
		for (auto s : {raiz + "/", base + "/themes/legacy/", base + "/"}) {
			std::ifstream f(s + b, std::ios::binary);
			if (!f) continue;
			std::stringstream o; o << f.rdbuf();
			auto* x = new F;
			x->d = std::regex_replace(o.str(), std::regex("\"token\\(font[^)]*\\)\""), "\"Palatino Linotype\"");
			x->d = std::regex_replace(x->d, std::regex("token\\([^)]*\\)"), "#ffffff");
			return (FileHandle)x;
		}
		return 0;
	}
	void Close(FileHandle h) override { delete (F*)h; }
	size_t Read(void* b, size_t s, FileHandle h) override { auto* f = (F*)h; s = std::min(s, f->d.size() - f->p); memcpy(b, f->d.data() + f->p, s); f->p += s; return s; }
	bool Seek(FileHandle h, long o, int q) override { auto* f = (F*)h; f->p = q == 0 ? o : q == 1 ? f->p + o : f->d.size() + o; return true; }
	size_t Tell(FileHandle h) override { return ((F*)h)->p; }
};
struct Des : RenderInterface {
	std::set<String> tex;
	CompiledGeometryHandle CompileGeometry(Span<const Vertex>, Span<const int>) override { return 1; }
	void RenderGeometry(CompiledGeometryHandle, Vector2f, TextureHandle) override {}
	void ReleaseGeometry(CompiledGeometryHandle) override {}
	CompiledShaderHandle CompileShader(const String&, const Dictionary&) override { return 1; }
	void RenderShader(CompiledShaderHandle, CompiledGeometryHandle, Vector2f, TextureHandle) override {}
	void ReleaseShader(CompiledShaderHandle) override {}
	TextureHandle LoadTexture(Vector2i& d, const String& s) override { tex.insert(s.substr(s.find_last_of("/") + 1)); d = {1000, 1300}; return 1; }
	TextureHandle GenerateTexture(Span<const byte>, Vector2i) override { return 1; }
	void ReleaseTexture(TextureHandle) override {}
	void EnableScissorRegion(bool) override {}
	void SetScissorRegion(Rectanglei) override {}
};
// Larguras reais da Palatino, arredondadas letra a letra, que é o pior caso do desenho no jogo.
struct Letra : FontEngineInterface {
	std::map<int, int> a[2]; std::map<int, FontMetrics> m; std::set<int> sem;
	Letra() { std::ifstream f("larguras.txt"); int n, c, v; while (f >> n >> c >> v) a[n][c] = v; }
	FontFaceHandle GetFontFaceHandle(const String&, Style::FontStyle, Style::FontWeight w, int s) override {
		int h = s * 2 + (w == Style::FontWeight::Bold); auto& x = m[h];
		x.size = s; x.ascent = s * .8f; x.descent = s * .25f; x.line_spacing = s * 1.2f; x.x_height = s * .45f; return h;
	}
	const FontMetrics& GetFontMetrics(FontFaceHandle h) override { return m[(int)h]; }
	FontEffectsHandle PrepareFontEffects(FontFaceHandle, const FontEffectList&) override { return 1; }
	int GetStringWidth(FontFaceHandle h, StringView s, const TextShapingContext&, Character) override {
		double w = 0;
		for (auto it = StringIteratorU8(s.begin(), s.begin(), s.end()); it; ++it) {
			int c = (int)*it; auto& t = a[h & 1];
			if (!t.count(c)) { sem.insert(c); continue; }
			w += std::round(t[c] * (h / 2) / 1000.);
		}
		return (int)w;
	}
	int GenerateString(RenderManager&, FontFaceHandle h, FontEffectsHandle, StringView s, Vector2f, ColourbPremultiplied, float, const TextShapingContext& c, TexturedMeshList&) override { return GetStringWidth(h, s, c, Character::Null); }
	int GetVersion(FontFaceHandle) override { return 1; }
};
struct Linha { String text; bool heading = false, half_spacer = false; };
static double agora() { return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

int main(int, char** a) {
	setvbuf(stdout, nullptr, _IONBF, 0);
	raiz = a[1]; base = a[2];
	Sis s; Arq f; Des r; Letra l;
	SetSystemInterface(&s); SetFileInterface(&f); SetRenderInterface(&r); SetFontEngineInterface(&l); Initialise();
	StyleSheetSpecification::RegisterProperty("click-sound", "none", true, true).AddParser("string");
	int falhas = 0;
	for (float esc : {1.f, 2.25f, 3.f}) {
		Context* x = CreateContext("c" + std::to_string(esc), {int(853 * esc), int(480 * esc)});
		// O jogo continua preenchendo o modelo da janela antiga, que a tela nova não usa.
		float px = 1; std::vector<Linha> linhas(3);
		auto c = x->CreateDataModel("help_window"); auto h = c.RegisterStruct<Linha>();
		h.RegisterMember("text", &Linha::text); h.RegisterMember("heading", &Linha::heading); h.RegisterMember("half_spacer", &Linha::half_spacer);
		c.RegisterArray<std::vector<Linha>>(); c.Bind("lines", &linhas);
		for (auto n : {"text_px", "bold_text_px", "line_height", "bold_line_height"}) c.Bind(n, &px);
		double t0 = agora();
		auto* d = x->LoadDocument("help_window.rml");
		if (!d) return 2;
		double carga = agora() - t0;
		d->SetProperty("--ui-scale", std::to_string(esc)); d->SetProperty("--hud-scale", std::to_string(esc));
		t0 = agora();
		d->Show(ModalFlag::None, FocusFlag::None); x->Update(); x->Render();
		double abre = agora() - t0;
		auto *painel = d->GetElementById("panel"), *janela = d->GetElementById("janela"), *fechar = d->GetElementById("fechar");
		Vector2f meio = painel->GetAbsoluteOffset(BoxArea::Border) + painel->GetBox().GetSize(BoxArea::Border) * .5f;
		auto centro = [&](Element* e) { Vector2f o = e->GetAbsoluteOffset(BoxArea::Border) + e->GetBox().GetSize(BoxArea::Border) * .5f; return meio + (o - meio) * esc; };
		auto clicar = [&](Vector2f p) {
			x->ProcessMouseMove(int(p.x), int(p.y), 0); x->Update();
			bool preso = !x->ProcessMouseButtonDown(0, 0); x->Update();
			bool ativo = fechar->IsPseudoClassSet("active");
			x->ProcessMouseButtonUp(0, 0); x->Update(); x->Render();
			if (!preso) { printf("clique passou para o jogo\n"); falhas++; }
			return ativo;
		};
		int paginas = 0; double pior = 0; float folga = 99;
		float dir = janela->GetAbsoluteOffset(BoxArea::Border).x + 530, pe = janela->GetAbsoluteOffset(BoxArea::Border).y + 411;
		auto conferir = [&](const String& q) {  // tudo o que está à vista fica dentro da janela
			ElementList ss; d->GetElementsByClassName(ss, "sharp-text");
			for (auto* e : ss) {
				if (!e->IsVisible(true) || e->IsClassSet("sharp-right")) continue;
				auto o = e->GetAbsoluteOffset(BoxArea::Border), t = e->GetBox().GetSize(BoxArea::Border) / esc;
				folga = std::min(folga, dir - o.x - t.x);
				if ((o.x + t.x > dir + 1 || o.y + t.y > pe) && falhas++ < 12) printf("%s: '%s' sai da caixa: %.1f de %.1f, %.1f de %.1f\n", q.c_str(), e->GetInnerRML().c_str(), o.x + t.x, dir, o.y + t.y, pe);
			}
			paginas++;
		};
		auto* menu = d->QuerySelector("tabset");
		ElementList ops; d->GetElementsByClassName(ops, "op");
		if (ops.size() != 18) falhas++;
		for (int i = 0; i < (int)ops.size(); i++) {
			t0 = agora(); clicar(centro(ops[i])); pior = std::max(pior, agora() - t0);
			auto* ps = menu->GetChild(1); int vis = 0;
			for (int k = 0; k < ps->GetNumChildren(); k++) vis += ps->GetChild(k)->IsVisible();
			if (!ops[i]->IsPseudoClassSet("selected") || vis != 1 || !ps->GetChild(i)->IsVisible()) { printf("aba %d nao abriu (%d a vista)\n", i, vis); falhas++; continue; }
			auto* dentro = ps->GetChild(i)->QuerySelector("tabset");
			if (!dentro) { conferir("pagina " + std::to_string(i)); continue; }
			auto *subs = dentro->GetChild(0), *sp = dentro->GetChild(1);
			for (int k = 0; k < subs->GetNumChildren(); k++) {
				clicar(centro(subs->GetChild(k)));
				if (!subs->GetChild(k)->IsPseudoClassSet("selected") || !sp->GetChild(k)->IsVisible() || !ops[i]->IsPseudoClassSet("selected")) { printf("lista %d/%d nao abriu\n", i, k); falhas++; }
				conferir("pagina " + std::to_string(i) + "/" + std::to_string(k));
			}
		}
		if (!clicar(centro(fechar))) { printf("o X nao recebe o clique\n"); falhas++; }
		if (clicar(centro(ops[3]))) { printf("o X ficou apertado\n"); falhas++; }
		x->ProcessMouseMove(int(3 * esc), int(300 * esc), 0); x->Update();
		if (!x->ProcessMouseButtonDown(0, 0)) { printf("fora da janela segurou o clique\n"); falhas++; }
		x->ProcessMouseButtonUp(0, 0);
		ElementList todos; d->GetElementsByTagName(todos, "span");
		printf("escala %.2f: %d textos, carga %.0f ms, abrir %.0f ms, trocar no maximo %.0f ms, %d paginas, folga a direita %.1f\n", esc, (int)todos.size(), carga, abre, pior, paginas, folga);
		RemoveContext(x->GetName());
	}
	for (auto& t : r.tex) printf("%s ", t.c_str());
	printf("\nletras sem largura: %d, avisos %d, falhas %d\n", (int)l.sem.size(), erros, falhas);
	Shutdown();  // sem isto o programa cai ao sair, porque as interfaces acima acabam antes do motor
	return falhas + erros ? 1 : 0;
}
