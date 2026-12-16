# Validação da migração para Rust — 16/12/2026

Código compilado: `17bf604`. CI Rust monitor bridge: https://github.com/felioxzarabo/Axios/actions/runs/49856772919 . Testes unitários, cinco testes HTTP de contrato e compilação release aprovados em Windows e Linux. Os testes do desktop com o protocolo compartilhado também passaram: https://github.com/felioxzarabo/Axios/actions/runs/49856773009 .

Executável Windows: `axios24-monitor.exe`.
SHA256: `E52EB91536A39EC7867BD57C2156630C0D739EA26C4F93DFD0267BBDAE7F0994`.

A instância Python foi substituída pelo executável Rust em 192.168.0.18:8768, conectado à AXIOS24E em 192.168.0.19:8086. Dois acessos ativos foram transferidos pela memória/entrada padrão, mantendo IDs, tokens, AUX, canal próprio e URLs. A validade importada foi limitada pelo horário de início do processo antigo; não foi estendida. Nenhum token ou arquivo de sessão foi adicionado ao repositório.

API real confirmou backend `rust`, conexão nos AUX3/AUX4 e 26 fontes por AUX. Teste físico pela API Rust: CH1 → AUX4 de -10,0 para -11,0 dB, seguido de restauração confirmada a -10,0 dB. Os 52 envios apresentados no painel terminaram sem alterações em relação ao estado anterior ao teste.

O administrador foi recarregado no navegador; recuperou a mesma seleção e URL de Ana/AUX3, com QR carregado e mesa conectada. Os links anteriores continuam válidos até sua expiração/revogação. O usuário ainda deve repetir a conferência no iPhone e a queda/retorno de Wi-Fi com esta implementação Rust. O mesmo cenário já havia passado na ponte Python.

Python permanece apenas como referência, ferramenta de teste/migração e fallback; a comunicação UDP e o servidor web ativos estão no executável Rust. Continuam pendentes outros AUX, nomes reais dos canais, FX/estéreo e persistência de acessos após reinício normal.
