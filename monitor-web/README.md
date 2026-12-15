# Monitor web — diagnóstico com mesa física e escrita limitada

Execute `python monitor-web/bridge.py` na raiz do repositório e abra http://127.0.0.1:8768/?live=1 . Python 3, sem pacotes externos. Encerre com Ctrl+C.

Esta ponte provisória Python lê exclusivamente os 26 envios CH1–24/DIGI L/R para AUX4 na mesa 192.168.0.19:8086. Usa consultas UDP 0x06, valida origem, tamanho e CRC, e sinaliza ausência de resposta após três segundos. A escrita aceita exclusivamente CH1 → AUX4, com valor entre -120 e 0 dB; rejeita outros canais, AUX e campos adicionais no servidor. Preserva PRE/POST, identifica o modelo antes de escrever, lê o valor atual e exige releitura igual após o comando. POST exige origem local e token efêmero da instância. Escuta HTTP apenas no próprio computador. O servidor entrega somente os arquivos públicos explicitamente permitidos. Nomes de canal são provisórios, por número; não são nomes lidos da mesa. Não inclui FX.

Sem `?live=1`, a página continua sendo demonstração desconectada. Nenhum valor salvo da demonstração é usado no modo real. No modo real, somente o fader e os botões -/+ de CH1 ficam disponíveis com conexão recente. O fader envia ao soltar. Durante confirmação os controles bloqueiam; erros são exibidos. Pausar envio e os demais canais permanecem bloqueados. Dados indisponíveis aparecem como travessão. Não há restauração automática de alterações feitas pelo usuário.

Validação em AXIOS24E / firmware AX24E 25.11.01.001: identificação por UDP, leitura completa dos 3518 registros e teste temporário CH1 → AUX4 em -60 dB, restaurado para desligado. Os 207 demais envios de entrada permaneceram iguais. O painel foi observado com a mesa conectada. Os snapshots pessoais do teste ficam fora do repositório.

Testes de protocolo: `python -m unittest discover -s monitor-web -p test_bridge.py`.

Próximas etapas: ponte definitiva Rust compartilhando o protocolo do aplicativo, nomes reais, autorização por músico/AUX, ampliar escrita validada, reconexão e testes de dispositivos. Este diagnóstico não oferece acesso pelo celular/rede, sessões ou administração multiusuário.

Teste pelo navegador: CH1 → AUX4 passou de -7,1 a -8,1 dB e retornou a -7,1; também validado evento do fader com redução a -7,2 e restauração a -7,1 dB. Cada operação foi confirmada por releitura da mesa. A ponte Python continua provisória, não é o servidor Rust definitivo.
