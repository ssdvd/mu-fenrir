-- Notícias do site: eventos, avisos e atualizações escritos pela equipe. Idempotente, roda depois do preparo.sql.
--   noticias.*       quem chama é a página Notícias do painel do OpenMU (publico/jogo/mercado/Noticias.cs).
--   site.noticias()  só leitura, só o que está no ar. O site não tem como escrever.
-- O que mudou em cada versão não entra aqui: vem do novidades.json, e o site junta os dois.
set client_min_messages = warning;
create schema if not exists noticias;
revoke all on schema noticias from public;

create table if not exists noticias.noticias (
  id bigint generated always as identity primary key,
  tipo text not null check (tipo in ('atualizacao', 'evento', 'aviso')),
  titulo text not null, resumo text not null, texto text not null,
  arte text not null check (arte in ('cavaleiro', 'fogo', 'raio', 'mago', 'lamina', 'elfa', 'ceu')),
  fixada boolean not null default false,
  inicio timestamptz, fim timestamptz check (fim > inicio),
  publicada timestamptz,  -- vazia = rascunho
  criada timestamptz not null default now(), alterada timestamptz not null default now(), autor text not null);

create or replace function noticias.erro(texto text) returns void language plpgsql as
$$ begin raise exception using errcode = 'P0001', message = texto; end $$;

-- Tudo que a tela da equipe mostra, com os rascunhos primeiro.
create or replace function noticias.listar() returns text language sql stable set search_path = pg_catalog as $$
  select coalesce(json_agg(n order by n.publicada desc nulls first, n.id desc), '[]')::text from noticias.noticias n $$;

-- Cria (n vazio) ou altera. Devolve o número. Salvar de novo o que já está no ar não muda a data.
create or replace function noticias.salvar(por text, n bigint, d jsonb) returns text language plpgsql set search_path = pg_catalog as $$
declare
  t text := coalesce(d ->> 'tipo', '');
  titulo_ text := btrim(coalesce(d ->> 'titulo', ''));
  resumo_ text := btrim(coalesce(d ->> 'resumo', ''));
  texto_ text := btrim(replace(coalesce(d ->> 'texto', ''), E'\r', ''), E' \n\t');
  arte_ text := coalesce(d ->> 'arte', '');
  fixada_ boolean := coalesce((d ->> 'fixada')::boolean, false);
  no_ar boolean := coalesce((d ->> 'no_ar')::boolean, false);
  inicio_ timestamptz := case when t = 'evento' then nullif(d ->> 'inicio', '')::timestamptz end;
  fim_ timestamptz := case when t = 'evento' then nullif(d ->> 'fim', '')::timestamptz end;
  r bigint;
begin
  if t not in ('atualizacao', 'evento', 'aviso') then perform noticias.erro('Escolha o tipo da notícia.'); end if;
  if arte_ not in ('cavaleiro', 'fogo', 'raio', 'mago', 'lamina', 'elfa', 'ceu') then perform noticias.erro('Escolha a imagem.'); end if;
  if titulo_ = '' or length(titulo_) > 90 then perform noticias.erro('Escreva um título de até 90 letras.'); end if;
  if length(resumo_) > 240 or no_ar and resumo_ = '' then perform noticias.erro('Escreva um resumo de até 240 letras.'); end if;
  if length(texto_) > 20000 or no_ar and texto_ = '' then perform noticias.erro('Escreva o texto, com até 20.000 letras.'); end if;
  if fim_ is not null and inicio_ is null then perform noticias.erro('Diga quando o evento começa.'); end if;
  if fim_ <= inicio_ then perform noticias.erro('O evento precisa terminar depois de começar.'); end if;
  if n is null then
    insert into noticias.noticias (tipo, titulo, resumo, texto, arte, fixada, inicio, fim, publicada, autor)
      values (t, titulo_, resumo_, texto_, arte_, fixada_, inicio_, fim_, case when no_ar then now() end, por) returning id into r;
  else
    update noticias.noticias set tipo = t, titulo = titulo_, resumo = resumo_, texto = texto_, arte = arte_, fixada = fixada_, inicio = inicio_, fim = fim_,
      publicada = case when no_ar then coalesce(publicada, now()) end, alterada = now(), autor = por where id = n returning id into r;
    if r is null then perform noticias.erro('Esta notícia foi apagada. Atualize a página.'); end if;
  end if;
  return r::text;
end $$;

create or replace function noticias.apagar(n bigint) returns text language sql set search_path = pg_catalog as $$
  with a as (delete from noticias.noticias where id = n returning id) select count(*)::text from a $$;

-- Evento que terminou deixa de ficar fixado, sem ninguém precisar lembrar.
create or replace function site.noticias() returns table (id bigint, tipo text, titulo text, resumo text, texto text, arte text, fixada boolean,
  inicio timestamptz, fim timestamptz, publicada timestamptz) language sql stable security definer set search_path = pg_catalog as $$
  select n.id, n.tipo, n.titulo, n.resumo, n.texto, n.arte, n.fixada and coalesce(n.fim > now(), true), n.inicio, n.fim, n.publicada
  from noticias.noticias n where n.publicada <= now() order by n.publicada desc limit 200 $$;

revoke all on all functions in schema noticias from public;
revoke all on function site.noticias() from public;
grant execute on function site.noticias() to site;
