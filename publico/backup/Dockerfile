FROM postgres:18
COPY rotina.sh /usr/local/bin/rotina.sh
COPY preparo.sql mercado.sql loja.sql ranking.sql baus.sql noticias.sql spots.sql pocoes.sql npcs.sql vip.sql cidades.sql arenas.sql fases.sql fases.json /usr/local/share/
RUN chmod +x /usr/local/bin/rotina.sh
# Sem root (uid 999). No host, a pasta de backups precisa ser desse uid.
USER postgres
HEALTHCHECK --interval=60s --timeout=5s --start-period=300s CMD test -f /tmp/preparado
ENTRYPOINT ["/usr/local/bin/rotina.sh"]
