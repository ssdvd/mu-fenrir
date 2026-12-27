#!/usr/bin/env bash
# Diz "sim" se este commit já passou no ensaio completo do CI nos últimos 7 dias. Uso: ja-passou.sh <dono/repo> <commit>
# Só conta execução do ci.yml por push ou à mão, que exige acesso de escrita no repo: a de um pull request de fora não vale.
# Na dúvida (API fora do ar, resposta estranha) diz "nao", e os testes rodam.
set -uo pipefail
repo=$1 commit=$2
desde=$(date -u -d '7 days ago' +%FT%TZ)
execucoes=$(gh api "repos/$repo/actions/workflows/ci.yml/runs?head_sha=$commit&per_page=100" \
  --jq ".workflow_runs[] | select(.event == \"push\" or .event == \"workflow_dispatch\") | select(.head_sha == \"$commit\" and .created_at > \"$desde\") | .id") || execucoes=""
for id in $execucoes; do
  resultado=$(gh api "repos/$repo/actions/runs/$id/jobs?per_page=100" --jq '.jobs[] | select(.name == "ensaio completo") | .conclusion') || continue
  if [ "$resultado" = success ]; then
    echo "O commit $commit já passou inteiro: https://github.com/$repo/actions/runs/$id" >&2
    echo sim
    exit 0
  fi
done
echo nao
