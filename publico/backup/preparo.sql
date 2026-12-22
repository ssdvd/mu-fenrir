-- Idempotente. Roda a cada subida e uma vez por dia, como superusuário.
set client_min_messages = warning;
\getenv senha_site SITE_DB_PW
\getenv chave_api SITE_CHAVE_API

-- 1. Contas de fábrica: senha igual ao usuário e algumas são de game master.
--    O site recusa esses nomes, então nenhum jogador perde a conta aqui.
delete from data."Account" where "LoginName" in (
  'test0','test1','test2','test3','test4','test5','test6','test7','test8','test9','test300','test400',
  'testgm','testgm2','testunlock','quest1','quest2','quest3','ancient','socket');

-- 2. No máximo 3 contas em jogo por IP (vale a partir da próxima subida do jogo).
update config."PlugInConfiguration" set "IsActive" = true
  where "TypeId" = '2c779f5e-379e-4ce0-bfcc-ca6455d757b3' and not "IsActive";

-- 2b. Servidores Odin e Thor, a 400x. Só mexe no estado de fábrica, para não desfazer mudanças do painel.
--     O cliente mostra um botão por grupo (ID / 20), por isso o Thor é o 20. Vale na próxima subida do jogo.
select count(*) = 3 as de_fabrica from config."GameServerDefinition" where "Description" in ('Server 0', 'Server 1', 'Server 2') \gset
\if :de_fabrica
  delete from config."GameServerDefinition" where "Description" = 'Server 2';
  update config."GameServerDefinition" set "Description" = 'Odin' where "Description" = 'Server 0';
  update config."GameServerDefinition" set "Description" = 'Thor', "ServerID" = 20 where "Description" = 'Server 1';
  update config."GameConfiguration" set "ExperienceRate" = 400, "MasterExperienceRate" = 400;
\endif

-- 2c. Trava de versão do cliente. O login original fica desligado: se o plugin não carregar, ninguém entra
--     (em vez de entrar qualquer versão). Vale na próxima subida do jogo.
insert into config."PlugInConfiguration" ("Id", "GameConfigurationId", "TypeId", "IsActive", "ExternalAssemblyName")
select '7c0c1e52-54d3-4c0b-9e9e-4d5552414c48', "Id", '7c0c1e52-54d3-4c0b-9e9e-4d5552414c48', true, 'Munin.Trava.dll'
  from config."GameConfiguration" limit 1
on conflict ("Id") do update set "IsActive" = true, "ExternalAssemblyName" = excluded."ExternalAssemblyName";
update config."PlugInConfiguration" set "IsActive" = false where "TypeId" = '4a816fe5-809b-4d42-af9f-1929fabd3295' and "IsActive";

-- 3. Chave da API usada pelo site para criar conta e trocar senha. Só o hash fica no banco.
insert into admin."ApiKey" ("Id", "Name", "KeyHash", "KeyPrefix", "Roles", "IsDisabled", "CreatedAt")
values ('5b0f2c1e-6a51-4f0e-9d53-0c5a5e0a5171', 'mu-online-site', encode(sha256(convert_to(:'chave_api', 'UTF8')), 'base64'),
        left(:'chave_api', 12), 'Operator', false, now())
on conflict ("Id") do update set "KeyHash" = excluded."KeyHash", "KeyPrefix" = excluded."KeyPrefix",
  "Roles" = excluded."Roles", "IsDisabled" = false;

-- 4. Usuário de banco do site: só enxerga o esquema "site", nunca as tabelas nem os hashes de senha.
create extension if not exists pgcrypto schema public;
select 'create role site login' where not exists (select from pg_roles where rolname = 'site') \gexec
alter role site with password :'senha_site' connection limit 20;
alter role site set statement_timeout = '5s';
create schema if not exists site;
grant usage on schema site to site;

create or replace view site.personagens_todos as
select a."LoginName" usuario, c."Name" nome, split_part(cc."Name", '||', 1) classe,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '560931ad-0901-4342-b7f4-fd2e2fcc0563'), 1)::int nivel,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '70cd8c10-391a-4c51-9aa4-a854600e3a9f'), 0)::int master,
  coalesce(max(s."Value") filter (where s."DefinitionId" = '89a891a7-f9f9-4ab5-af36-12056e53a5f7'), 0)::int resets,
  c."PlayerKillCount" pk, split_part(m."Name", '||', 1) mapa, c."Experience" experiencia,
  c."CharacterStatus" situacao, g."Name" guilda
from data."Character" c
join data."Account" a on a."Id" = c."AccountId"
join config."CharacterClass" cc on cc."Id" = c."CharacterClassId"
left join config."GameMapDefinition" m on m."Id" = c."CurrentMapId"
left join data."StatAttribute" s on s."CharacterId" = c."Id"
left join guild."GuildMember" gm on gm."Id" = c."Id"
left join guild."Guild" g on g."Id" = gm."GuildId"
group by a."LoginName", c."Id", cc."Name", m."Name", g."Name";
revoke all on site.personagens_todos from public;

-- Rankings sem game masters e sem o nome da conta.
create or replace view site.ranking as
select nome, classe, nivel, master, resets, pk, guilda, experiencia from site.personagens_todos where situacao = 0;
create or replace view site.guildas as
select g."Name" nome, g."Score" pontos, count(gm."Id")::int membros
from guild."Guild" g left join guild."GuildMember" gm on gm."GuildId" = g."Id" group by g."Id";
create or replace view site.taxas as
select (select "ExperienceRate" from config."GameConfiguration" limit 1) * max("ExperienceRate") experiencia,
  (select "MaximumLevel" from config."GameConfiguration" limit 1)::int nivel_maximo, count(*)::int servidores,
  (select count(*) from data."Account")::int contas,
  string_agg("Description", ' e ' order by "ServerID") nomes
from config."GameServerDefinition";

-- Devolve uma marca que muda quando a senha muda (derruba sessões antigas), ou nulo se a senha não confere.
create or replace function site.marca(u text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select left(encode(sha256(convert_to("PasswordHash", 'UTF8')), 'hex'), 16) from data."Account" where "LoginName" = u and "State" in (0, 1) $$;
create or replace function site.conferir(u text, s text) returns text language sql stable security definer set search_path = pg_catalog as
$$ select site.marca(u) from data."Account" where "LoginName" = u and "PasswordHash" = public.crypt(s, "PasswordHash") $$;
create or replace function site.personagens(u text) returns table (nome text, classe text, nivel int, master int, resets int, pk int, mapa text)
language sql stable security definer set search_path = pg_catalog as
$$ select nome, classe, nivel, master, resets, pk, mapa from site.personagens_todos where usuario = u order by nivel desc, nome $$;
revoke all on function site.marca(text), site.conferir(text, text), site.personagens(text) from public;
grant execute on function site.marca(text), site.conferir(text, text), site.personagens(text) to site;
grant select on site.ranking, site.guildas, site.taxas to site;
