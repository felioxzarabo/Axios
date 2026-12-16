# Servidor padrão migrado para Rust

O servidor atual é `axios24-monitor.exe`, descrito em [monitor-bridge/README.md](../monitor-bridge/README.md). Ele incorpora estes arquivos web e mantém a mesma API. A implementação `bridge.py` abaixo permanece como referência e fallback da migração, não como requisito para operar.

---

# Monitor web — AUX3/AUX4 e acessos individuais

## Iniciar

Python 3, sem pacotes externos:

```
python monitor-web/bridge.py
```

Administrador: http://127.0.0.1:8768/admin.html . Monitor do operador: http://127.0.0.1:8768/?live=1 . Encerre com Ctrl+C.

Para celulares na mesma rede, passe o IPv4 do computador explicitamente:

```
python monitor-web/bridge.py --lan 192.168.0.18
```

Se o computador mudar de endereço, adapte esse argumento. A mesa está configurada em `TARGET`, atualmente 192.168.0.19:8086. Nenhuma configuração de rede da mesa ou regra de firewall é alterada pelo programa.

## Administrador e músico

No administrador local, crie nome, escolha AUX3 ou AUX4 e defina o canal próprio. Copie o link individual e envie ao músico conectado ao mesmo Wi-Fi. O link é uma credencial: concede controle dos envios somente para o AUX atribuído. Não compartilhe publicamente. Não há login em nuvem nem instalação no telefone. O administrador gera o QR code localmente para cada link. Links atribuídos ao mesmo AUX controlam a mesma mix. Atribua AUX3 a um músico e AUX4 a outro para mixes independentes.

O operador pode revogar o acesso. Leituras e comandos posteriores são rejeitados no servidor; o painel bloqueia em até um ciclo de atualização. A revogação aguarda comandos que já estejam em execução. Links expiram em oito horas e são invalidados ao reiniciar; não são gravados em disco. O canal próprio fica destacado, e não limita os demais envios da mix.

AUX3 e AUX4 estão habilitados e foram testados na mesa física. Os demais AUX precisam de validação antes de serem atribuídos. São 26 fontes: CH1–24 e DIGI L/R; FX não está incluído. Nomes provisórios por número.

## Escrita e sincronização

A ponte consulta os envios uma vez por segundo, valida origem UDP, comprimento e CRC. Escrever exige conexão recente, modelo reconhecido e releitura igual ao valor solicitado. Preserva bits PRE/POST. Uma alteração é executada de cada vez; uma segunda concorrente recebe erro de ocupado sem fila. Não há repetição automática após timeout nem restauração automática de alterações feitas pelo usuário.

Faders enviam ao soltar; -/+ ajustam 1 dB; pausa desliga somente o envio e permite retomar seu valor anterior na mesma sessão de página. Depois de recarregar, um envio desligado sem histórico não pode ser retomado para um volume presumido. Dados indisponíveis aparecem como travessão. Demonstração sem `?live=1` permanece desconectada.

Servidor aceita apenas canal 0–25 e AUX3/AUX4, com autorização da atribuição em cada leitura e comando, nunca registros arbitrários, phantom, cenas, MAIN ou outros AUX. Admin é restrito ao endereço loopback; a interface LAN exige token individual em cada leitura e escrita. POST exige origem correta. Tokens de convite ficam no fragmento do link e cabeçalho de autorização; não entram nos logs de requisição. HTTP local não é criptografado: use somente rede privada de teste confiável. A proteção não bloqueia outros aplicativos que tenham acesso direto ao protocolo da mesa.

## Validação

```
python -m unittest discover -s monitor-web -p test_bridge.py
node --check monitor-web/monitor.js
node --check monitor-web/admin.js
```

Testes verificam mapeamento dos 26 canais de AUX3/AUX4 e isolamento entre as duas mixes, preservação PRE/POST, CRC, permissões HTTP, revogação, expiração, bloqueio de admin pela LAN e ausência de resposta recente. Testes automatizados não enviam comandos à mesa.

Hardware AXIOS24E / AX24E 25.11.01.001: leitura dos 3518 registros, CH1 → AUX4 em -60 dB e restauração; mais 207 envios de entrada inalterados nessa rodada inicial. Posteriormente CH1 foi testado pelo navegador em ambos os sentidos pelo operador e pelo usuário.

## Alcance

Ponte Python provisória; não é o servidor Rust definitivo. Ainda faltam autenticação persistente do operador para instalação em produção, configuração de mesa, nomes reais, FX, outros AUX/estéreo, teste de múltiplos aparelhos Android/iPhone e migração para Rust. Não há validação em ensaio/show.

Rodada ampliada validada: CH4 → AUX4 de -9,3 para -10,3 dB e volta a -9,3; CH7 → AUX4 pausado e retomado a -13,3 dB. Cadastro temporário, leitura individual, bloqueio de outro AUX e revogação também conferidos no servidor real. Interface LAN respondeu e recusou leitura sem token e acesso ao administrador. O acesso a partir de telefone físico ainda precisa ser testado; nenhuma regra de firewall foi modificada.


## Rodada de isolamento AUX3 / AUX4

O operador pode abrir http://127.0.0.1:8768/?live=1&aux=3 ou http://127.0.0.1:8768/?live=1&aux=4 . Para músicos, o AUX vem exclusivamente da sessão: alterar o endereço não permite ler outro retorno, e um comando com AUX diferente é recusado no servidor. A cache e a indicação de resposta recente são independentes por AUX. Cada envio confirmado preserva PRE/POST e não modifica o outro AUX.

Teste físico de 16/12/2026, sem fones/caixas conectados: CH1 → AUX3 em -60 dB e CH1 → AUX4 em -61 dB, separadamente. Conferidos os 208 envios de entrada: nenhum outro envio mudou em cada teste, e todos os valores iniciais foram restaurados. Teste no navegador de AUX3 também confirmado e restaurado para desligado. Os relatórios completos e snapshots permanecem locais, fora do repositório.

A alternância de sessões UDP durante o diagnóstico mostrou respostas incompletas. A ponte agora compartilha um único socket UDP entre leitura e escrita, com exclusão mútua, em vez de abrir uma porta nova por comando. A confirmação admite uma leitura antiga logo após a escrita e aguarda o valor esperado por tempo limitado, sem repetir automaticamente a escrita.

Dois acessos temporários reais foram lidos simultaneamente; leituras e comandos cruzados foram recusados. Revogar o acesso de AUX3 não interrompeu o de AUX4. Os testes automatizados incluem esses casos, escrita concorrente recusada sem fila, sessão UDP compartilhada e confirmação tardia. Ainda é necessário validar dois celulares físicos simultâneos nesta rodada. Reiniciar a ponte invalida links anteriores; gere novos links para o teste.


## Leitura e toque no celular

Puxador mobile retangular de 48 × 44 px e área do controle de 50 px de altura. Botões de ajuste 48 × 48 px; nomes 18 px, níveis 20 px e busca 16 px. Tipografia de navegação, metadados e botões também ampliada, com layout de ações em duas linhas abaixo de 360 px. Conferido no Chromium em larguras de 390 e 320 px sem transbordamento horizontal. O toque no Safari do iPhone requer retorno do usuário.

No monitor conectado, cada fonte é identificada uma única vez (CH01, CH02 ou DIGI L/R); a categoria continua nas abas. O AUX atribuído aparece no topo. O cartão fixo destaca a entrada escolhida no cadastro, não representa outro AUX. Os números continuam provisórios até a leitura dos nomes reais da mesa.


## Recuperar e compartilhar acessos ativos

Clique no cartão do músico em Acessos ativos. O painel mostra nome, AUX, link e QR code daquele mesmo acesso; selecione outro cartão para alternar e volte ao primeiro sem gerar outra credencial. A seleção é mantida ao atualizar a página enquanto a sessão continua ativa. Copiar link e Abrir monitor do músico usam sempre o acesso selecionado. Revogar é uma ação separada e não seleciona outro cartão.

A lista geral não expõe os links. A recuperação usa `/api/admin/invite?id=...`, restrito ao administrador loopback e ao token da instância. Sessões expiradas/revogadas não podem ter convites recuperados. O QR code é gerado no navegador com a biblioteca MIT `qrcode-generator` 2.0.4 distribuída localmente; nenhuma credencial é enviada a um gerador de QR externo. Origem, versão, hash e licença estão em `vendor/`.

Teste de interface: alternância Ana/AUX3 ↔ Cris/AUX4, recuperação do mesmo link e mesmo QR da Ana após alternar e após atualizar a página. Conferido em 390 px sem transbordamento. Um QR de teste foi decodificado por um leitor independente, confirmando o URL completo. Testes do servidor cobrem recuperação estável após criar outro acesso, bloqueio pela LAN/sem token e indisponibilidade após revogação/expiração.

O armazenamento das sessões continua em memória. Reiniciar a ponte invalida os links; o operador deve recriar os acessos. Na instalação desta versão, os dois cadastros ativos foram preservados por metadados e recriados: os links anteriores devem ser substituídos pelos novos exibidos no administrador. Nenhuma alteração de áudio foi necessária.
