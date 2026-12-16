# Validação da migração para Rust — 16/12/2026

Código compilado: `17bf604`. CI Rust monitor bridge: https://github.com/felioxzarabo/Axios/actions/runs/49856772919 . Testes unitários, cinco testes HTTP de contrato e compilação release aprovados em Windows e Linux. Os testes do desktop com o protocolo compartilhado também passaram: https://github.com/felioxzarabo/Axios/actions/runs/49856773009 .

Executável Windows: `axios24-monitor.exe`.
SHA256: `E52EB91536A39EC7867BD57C2156630C0D739EA26C4F93DFD0267BBDAE7F0994`.

A instância Python foi substituída pelo executável Rust em 192.168.0.18:8768, conectado à AXIOS24E em 192.168.0.19:8086. Dois acessos ativos foram transferidos pela memória/entrada padrão, mantendo IDs, tokens, AUX, canal próprio e URLs. A validade importada foi limitada pelo horário de início do processo antigo; não foi estendida. Nenhum token ou arquivo de sessão foi adicionado ao repositório.

API real confirmou backend `rust`, conexão nos AUX3/AUX4 e 26 fontes por AUX. Teste físico pela API Rust: CH1 → AUX4 de -10,0 para -11,0 dB, seguido de restauração confirmada a -10,0 dB. Os 52 envios apresentados no painel terminaram sem alterações em relação ao estado anterior ao teste.

O administrador foi recarregado no navegador; recuperou a mesma seleção e URL de Ana/AUX3, com QR carregado e mesa conectada. Os links anteriores continuam válidos até sua expiração/revogação. O usuário ainda deve repetir a conferência no iPhone e a queda/retorno de Wi-Fi com esta implementação Rust. O mesmo cenário já havia passado na ponte Python.

Python permanece apenas como referência, ferramenta de teste/migração e fallback; a comunicação UDP e o servidor web ativos estão no executável Rust. Continuam pendentes outros AUX, nomes reais dos canais, FX/estéreo e persistência de acessos após reinício normal.


## Oito AUX e nomes — 16/12/2026

Código compilado: `40a3d2c`. CI: https://github.com/felioxzarabo/Axios/actions/runs/49862620304 . Testes Rust e seis testes HTTP passaram em Windows/Linux e os seis contratos passaram novamente no executável Windows local.

Instância atual: `ponte-rust-aux8/axios24-monitor.exe`. Os dois acessos existentes foram preservados na transferência da versão anterior. Teste físico de um envio (CH1) em cada AUX1…AUX8: alteração confirmada e restauração imediata do volume inicial. Os 208 envios de entrada terminaram sem diferenças em relação ao estado anterior. O relatório completo permanece local, fora do repositório. A confirmação é de controle por protocolo, sem teste acústico: o usuário informou que todas as saídas estavam sem fones/caixas.

A mesa respondeu às 26 consultas de nomes, todos vazios nesta configuração. O painel mantém o número do canal. A leitura de um nome personalizado real ainda deve ser conferida quando o usuário renomear um canal na interface oficial; nenhum nome foi escrito pelo teste. A exibição foi verificada em simulação: Voz no canal fixo, Guitarra no CH24, busca por nome e por CH24, com indicação explícita de SIMULAÇÃO.

O administrador foi conferido no navegador, conectado à mesa e com as oito opções de AUX. O atalho de inicialização foi atualizado para esta versão. FX, estéreo e persistência normal dos acessos após reinício continuam pendentes.

SHA256 do executável atual dos oito AUX: `8E8C85AC7D2482EAF2A17BED56FA4A3E6FFAB18835490083B4011845BDC358A1`.
