# Backlog Axios

## Interface — observações do teste visual

- [ ] Knobs: aumentar a folga entre rótulo, círculo e valor, nos modos Normal e Analógico. Avaliar raio visual 2 px menor sem reduzir a área clicável. Inclui Threshold, Ratio, Gain, Attack, Release, PAN, COMP e EQ.
- [ ] Grupos DCA/MUTE: separar as duas linhas verticalmente em mais 1–2 px.
- [ ] Envios PRE/POST: aumentar o espaçamento vertical entre os botões e os elementos vizinhos.
- [ ] Faders: reservar meia altura do puxador nas extremidades; no mínimo, o puxador inteiro deve ficar visível acima do box do nome do canal. Preservar a faixa de dB e verificar também a posição máxima.
- [ ] Conferir os ajustes em diferentes escalas de tela e nas duas visualizações.

## Funcionamento e segurança

- [ ] Implementar Recall Safe real na mesa com mapeamento validado. Enquanto isso, bloquear recall ao vivo quando SAFE estiver ativo, sem enviar a cena inteira.
- [ ] Validar mapeamentos e cenas em Axios 24 física; suporte a 24S ainda não confirmado.
- [ ] Confirmar sincronização completa/ACK antes de anunciar gravação na mesa.
- [ ] Refazer Auto-Gain com janela de medição, rejeição de silêncio e dados antigos, limite de variação e revisão do usuário.
- [ ] Verificar assinatura/autenticidade de atualizações e vincular binários ao código compilado.
- [ ] Aplicar e testar os mesmos fixes nas implementações C++ e Android.
- [ ] Remover o caminho D:\\src\\axios24 do emulador e substituir assinatura Android de debug.

## Primeira rodada Rust — em implementação

- Conexão só confirmada depois de resposta válida; UDP ignora outros endpoints.
- Escritas bloqueadas sem resposta recente ou firmware reconhecido.
- Importação de .scn entra em modo offline, sem alterar a mesa.
- Recall Safe ao vivo deixa de prometer proteção inexistente e bloqueia a operação.
- Remoção da senha alternativa fixa 1234 após troca de senha.
- Atualizador aponta para este repositório, evitando substituir os fixes por uma versão upstream.

Não há validação em hardware nesta rodada. Os binários originais baixados para análise continuam sem alterações.
