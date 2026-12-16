# Backlog Axios

## Interface — ajustes implementados, aguardando revisão visual

- [x] Knobs: raio visual 2 px menor, centro 2 px abaixo e mais 2 px de altura para o valor, preservando a largura e a área clicável. Componente comum aos modos Normal e Analógico.
- [x] Grupos DCA/MUTE: mais 2 px entre as duas linhas.
- [x] Envios PRE/POST: mais 2 px entre as linhas de envios AUX.
- [x] Faders: reservar meia altura do puxador mais 2 px nas extremidades. Faixa de dB preservada; teste de contenção nas posições mínima e máxima. Em espaços insuficientes, não desenhar o fader sobre a faixa do nome.
- [ ] Conferir os ajustes em diferentes escalas de tela e nas duas visualizações.

## Funcionamento e segurança

- [x] Corrigir no Rust os canais errados, CRC, validação/preservação de cenas, notch sem sinal, VU e arquivos inválidos (B01–B07/B09–B11). Ver `FIXES-RODADA2.md`; 31 testes por sistema em Windows/Linux.
- [x] Aplicar AutoMix ao DSP multitrack local e identificar esse alcance na interface (B08).
- [ ] Habilitar AutoMix na mesa física somente após validar medição, controle de ganho e recuperação de estado no hardware.

- [ ] Implementar Recall Safe real na mesa com mapeamento validado. Enquanto isso, bloquear recall ao vivo quando SAFE estiver ativo, sem enviar a cena inteira.
- [ ] Validar mapeamentos e cenas em Axios 24 física; suporte a 24S ainda não confirmado.
- [ ] Confirmar sincronização completa/ACK antes de anunciar gravação na mesa.
- [x] Auto-Gain com janela de amostras recentes do canal, cancelamento no silêncio e limite de 6 dB por acionamento. Validar acusticamente antes de uso ao vivo.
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

## Feature — admin e monitor pessoal por músico (solicitação do usuário)

- [ ] Pesquisar e especificar após a rodada de bugs: operador administra acessos; cada músico controla exclusivamente seu AUX mono ou par estéreo autorizado.
- [ ] Convite por QR code/link com token individual, nome do músico, AUX atribuído e revogação imediata pelo operador.
- [ ] Autorizar no servidor cada comando e cada assinatura de telemetria. Esconder controles na interface não constitui isolamento de permissões.
- [ ] Liberar inicialmente apenas níveis dos envios para o AUX atribuído; master do AUX, pan estéreo e limites de volume dependem de autorização do operador.
- [ ] Bloquear alterações em MAIN L/R, pré-amplificador/phantom, cenas, roteamento, outros AUX e configurações globais.
- [ ] Considerar um servidor/ponte local Rust com clientes web de celular, mantendo um único ponto de escrita validado para a mesa. Acesso pela LAN deve funcionar sem nuvem.
- [ ] Definir comportamento ao reconectar, expirar sessão, trocar cenas ou encerrar o servidor; registrar alterações e mostrar dispositivos conectados ao operador.
- [ ] Testes de autorização cruzada: token do AUX1 não pode ler ou escrever AUX2/MAIN, inclusive enviando requisições manualmente.
- [ ] Auditar o modo monitor pessoal existente: atualmente é uma tela/trava local; não comprova autenticação ou autorização para múltiplos usuários.
- [ ] Explicar o limite de alcance: o servidor controla seus próprios clientes; clientes com acesso direto ao protocolo da mesa exigem avaliação da proteção da própria rede/mesa.


## Atualização — monitor web com AUX3/AUX4 (16/12/2026)

- [x] Administrador local cria e revoga links efêmeros por músico, com AUX3 ou AUX4 atribuído e canal próprio em destaque.
- [x] Servidor Python provisório autoriza leitura e escrita por AUX; testes cruzados AUX3/AUX4, revogação e expiração.
- [x] Teste físico de CH1 nos dois AUX, conferência dos 208 envios de entrada e restauração dos valores iniciais.
- [x] Compartilhar uma sessão UDP para as leituras e escritas de todos os clientes.
- [ ] Testar dois celulares físicos simultâneos, cada um com um AUX diferente.
- [ ] Migrar a ponte para Rust; suporte aos outros AUX, FX, estéreo, nomes reais e QR code continuam pendentes.

Detalhes e limites atuais: `monitor-web/README.md`. As anotações históricas anteriores descrevem as rodadas em que foram escritas.


## Atualização — ponte Rust (16/12/2026)

- [x] Servidor Rust independente, com painel e QR incorporados ao executável.
- [x] Compartilhar o enquadramento e CRC do protocolo com desktop/emulador.
- [x] Testes de API/permissões, build e execução simulada em Windows/Linux.
- [x] Transferir os dois acessos ativos sem mudar seus links nem ampliar a validade.
- [x] Confirmar leitura de AUX3/AUX4 e escrita/restauração de um envio na mesa física pela API Rust.
- [ ] Repetir queda/retorno de Wi-Fi no iPhone contra a ponte Rust; aprovado anteriormente na ponte Python.

Ver `monitor-bridge/README.md` e `monitor-bridge/VALIDACAO.md`. Outros AUX, nomes reais, FX/estéreo e persistência após reinício normal continuam pendentes.


## Atualização — oito AUX e leitura de nomes (16/12/2026)

- [x] Habilitar AUX1–AUX8 com testes de autorização de todos os 56 pares cruzados.
- [x] Validar alteração e restauração de um envio em cada AUX físico; os 208 envios terminaram sem diferenças.
- [x] Consultar os 26 nomes pela sessão UDP compartilhada, sem comando de renomeação.
- [x] Exibir nomes personalizados e permitir busca por nome ou número sem repetir o identificador na tela.
- [ ] Conferir um nome personalizado na mesa real após o usuário renomear um canal: as 26 respostas atuais são vazias.
- [x] Atualizar a ponte Rust preservando os dois links existentes e sem ampliar a validade.

FX, estéreo e persistência dos acessos após reinício continuam pendentes. Detalhes em `monitor-bridge/VALIDACAO.md`.
