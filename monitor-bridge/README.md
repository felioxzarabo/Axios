# Axios Monitor — servidor Rust

Executável independente do aplicativo desktop, sem Python, Node ou conexão com nuvem para operar. Painel e QR generator são incorporados ao binário. Disponibiliza os envios CH1–24 e DIGI L/R para AUX1 a AUX8, com administrador loopback e acessos individuais por músico na LAN.

## Executar no Windows

```
axios24-monitor.exe --lan 192.168.0.18 --mixer 192.168.0.19:8086
```

Administrador: http://127.0.0.1:8768/admin.html . Crie ou selecione o músico e compartilhe seu link/QR. O músico usa o mesmo Wi-Fi. `--lan` deve ser o IPv4 privado deste computador. Sem esse argumento, apenas o computador local é atendido. Não modifica firewall ou rede da mesa.

Cada sessão é autorizada em toda leitura e comando. Somente o AUX atribuído fica disponível. Administrador e recuperação de convites são restritos ao loopback. A revogação espera um comando já em execução terminar e bloqueia os seguintes. Links expiram em até oito horas e ficam na memória; reiniciar normalmente invalida os acessos.

O fader envia ao soltar e só mostra sucesso após a releitura confirmar o valor. Não há fila de comandos nem repetição automática de escritas após timeout. Polling e escrita compartilham um único socket UDP. Falta de resposta recente impede escrita. O protocolo de enquadramento/CRC é compartilhado com o desktop em `src/wire.rs`. Preserva PRE/POST. Não altera MAIN, phantom, cenas ou roteamento.

## Compilar e testar

```
cargo test --locked --manifest-path monitor-bridge/Cargo.toml
cargo build --locked --release --manifest-path monitor-bridge/Cargo.toml
python monitor-bridge/tests/http_contract.py --binary monitor-bridge/target/release/axios24-monitor.exe
```

No Linux, remova `.exe`. O Python é usado somente pelos testes de contrato e pela ferramenta de migração, nunca pelo servidor normal. O crate tem lockfile próprio e não depende da interface gráfica. A simulação é explícita: `axios24-monitor.exe --simulate --port 8770`. Não se comunica com hardware, e o painel indica SIMULAÇÃO.

## Transferir uma instância Python já ativa

`migrate_from_python.py` é uma ferramenta de transição, não uma parte do servidor. Consulta os convites pelo administrador local, mantém credenciais apenas na memória e envia os acessos à entrada padrão da nova instância Rust. Preserva IDs, tokens, nomes, AUX e canal próprio. Não grava senhas ou tokens em arquivo e não os imprime. Aguarda o encerramento da ponte anterior antes de iniciar a nova; se a inicialização falhar, pode reativar a implementação Python com os mesmos acessos.

O argumento obrigatório `--old-started-unix` deve vir do horário real de início do processo Python. Como a API antiga não informa a expiração individual, a migração usa o prazo conservador de oito horas menos a idade do processo antigo: nunca estende a validade. Pode reduzir a validade restante de sessões criadas mais tarde. Se a API de origem não informa a expiração e o processo tem oito horas ou mais, a migração recusa preservar os acessos e mantém a ponte anterior intacta. Versões Rust que fornecem `expiresInSeconds` usam o prazo individual restante, descontando o tempo da transferência.

A importação Rust só existe na inicialização por `--import-sessions-stdin`, não por HTTP. Exige uma instância sem acessos e valida todas as entradas antes de aceitar a transferência. Tokens são obtidos do gerador seguro do sistema operacional.

## Alcance atual

AUX1 a AUX8 foram validados em leitura, escrita e restauração na mesa física. Os nomes dos canais são consultados com opcode 0x2E, em lotes de quatro por ciclo, usando a mesma sessão UDP. Nomes vazios mantêm CH01…CH24/DIGI L/R. FX e estéreo continuam pendentes. HTTP usa rede privada confiável; a autorização deste servidor não bloqueia aplicativos que acessem diretamente o protocolo da mesa. A sessão do músico bloqueia os controles ao perder a rede e atualiza os valores ao reconectar; o cenário foi testado pelo usuário na ponte anterior e deve ser repetido após a troca.


## Atualização com oito AUX e nomes

O administrador permite AUX1–AUX8. A autorização compara sempre a sessão com o AUX solicitado; os testes verificam os 56 pares cruzados possíveis. A consulta numérica é dividida em lotes de 52 registros, evitando exceder o tamanho de um quadro de resposta. Os nomes são atualizados em aproximadamente sete segundos, sem usar comando de renomeação.

A API de convite inclui `expiresInSeconds`, permitindo uma transferência exata de validade em atualizações futuras. A ferramenta de handoff também aceita `--source-backend rust --fallback-binary CAMINHO_DA_VERSAO_ANTERIOR`; preserva credenciais apenas na memória e pode reativar a versão anterior se a nova não iniciar.
