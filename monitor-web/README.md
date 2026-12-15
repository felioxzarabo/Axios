# Monitor web — AUX4 e acessos individuais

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

No administrador local, crie nome, AUX4 e canal próprio. Copie o link individual e envie ao músico conectado ao mesmo Wi-Fi. O link é uma credencial: concede controle dos envios para AUX4. Não compartilhe publicamente. Não há login em nuvem, instalação no telefone ou QR code nesta etapa. Vários links de AUX4 controlam a mesma mix, não mixes independentes.

O operador pode revogar o acesso. Leituras e comandos posteriores são rejeitados no servidor; o painel bloqueia em até um ciclo de atualização. A revogação aguarda comandos que já estejam em execução. Links expiram em oito horas e são invalidados ao reiniciar; não são gravados em disco. O canal próprio fica destacado, e não limita os demais envios da mix.

Somente AUX4 está habilitado: os demais AUX precisam de validação física antes de serem atribuídos. São 26 fontes: CH1–24 e DIGI L/R; FX não está incluído. Nomes provisórios por número.

## Escrita e sincronização

A ponte consulta os envios uma vez por segundo, valida origem UDP, comprimento e CRC. Escrever exige conexão recente, modelo reconhecido e releitura igual ao valor solicitado. Preserva bits PRE/POST. Uma alteração é executada de cada vez; uma segunda concorrente recebe erro de ocupado sem fila. Não há repetição automática após timeout nem restauração automática de alterações feitas pelo usuário.

Faders enviam ao soltar; -/+ ajustam 1 dB; pausa desliga somente o envio e permite retomar seu valor anterior na mesma sessão de página. Depois de recarregar, um envio desligado sem histórico não pode ser retomado para um volume presumido. Dados indisponíveis aparecem como travessão. Demonstração sem `?live=1` permanece desconectada.

Servidor aceita apenas canal 0–25 e AUX4, nunca registros arbitrários, phantom, cenas, MAIN ou outros AUX. Admin é restrito ao endereço loopback; a interface LAN exige token individual em cada leitura e escrita. POST exige origem correta. Tokens de convite ficam no fragmento do link e cabeçalho de autorização; não entram nos logs de requisição. HTTP local não é criptografado: use somente rede privada de teste confiável. A proteção não bloqueia outros aplicativos que tenham acesso direto ao protocolo da mesa.

## Validação

```
python -m unittest discover -s monitor-web -p test_bridge.py
node --check monitor-web/monitor.js
node --check monitor-web/admin.js
```

Testes verificam mapeamento de todos os 26 canais exclusivamente para AUX4, preservação PRE/POST, CRC, permissões HTTP, revogação, expiração, bloqueio de admin pela LAN e ausência de resposta recente. Testes automatizados não enviam comandos à mesa.

Hardware AXIOS24E / AX24E 25.11.01.001: leitura dos 3518 registros, CH1 → AUX4 em -60 dB e restauração; mais 207 envios de entrada inalterados nessa rodada inicial. Posteriormente CH1 foi testado pelo navegador em ambos os sentidos pelo operador e pelo usuário.

## Alcance

Ponte Python provisória; não é o servidor Rust definitivo. Ainda faltam autenticação persistente do operador para instalação em produção, QR code, configuração de mesa, nomes reais, FX, outros AUX/estéreo, teste de múltiplos aparelhos Android/iPhone e migração para Rust. Não há validação em ensaio/show.

Rodada ampliada validada: CH4 → AUX4 de -9,3 para -10,3 dB e volta a -9,3; CH7 → AUX4 pausado e retomado a -13,3 dB. Cadastro temporário, leitura individual, bloqueio de outro AUX e revogação também conferidos no servidor real. Interface LAN respondeu e recusou leitura sem token e acesso ao administrador. O acesso a partir de telefone físico ainda precisa ser testado; nenhuma regra de firewall foi modificada.
