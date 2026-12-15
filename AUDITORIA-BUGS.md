# Auditoria adicional — 15/12/2026

**Atualização:** as correções e os limites da rodada seguinte estão em `FIXES-RODADA2.md`. A lista abaixo registra a evidência original, anterior às correções. O AutoMix agora atua no áudio local; sua atuação na mesa física continua pendente.

Base: branch `audit/additional-bugs`, derivada de `fix/rust-safety`.
Nenhum comando foi enviado à mesa física. Os testes usam estado local e canais de mensagens de teste.

## Evidência executada

[Execução dos diagnósticos e da suíte existente](https://github.com/felioxzarabo/Axios/actions/runs/49587121096): **9 reproduções confirmadas**, além de **16 testes existentes aprovados**.

Os diagnósticos ficam ignorados na suíte normal e são executados explicitamente com:

`cargo test --locked --bin axios24 audit_ -- --ignored --test-threads=1 --nocapture`

Importante: estes testes afirmam o comportamento defeituoso para comprovar sua existência. Passarem não significa que o defeito esteja corrigido. Ao corrigir cada item, substituí-los por testes de regressão que exijam o comportamento correto.

## Falhas confirmadas por execução offline

| ID | Prioridade | Reprodução e consequência | Código | Correção proposta |
| --- | --- | --- | --- | --- |
| B01 | Alta | Copiar AUX1 para AUX2 também modifica o primeiro registrador do AUX3 (`0x728`). O laço copia até `0x7B`, mas o bloco de saída tem tamanho `0x6D`. Também deixa de copiar parâmetros iniciais do AUX desejado. | `src/model.rs:2075`, `paste_channel_from` | Definir listas de parâmetros por tipo de canal; limitar cada escrita ao destino e tratar GEQ separadamente. Testar todos os vizinhos, inclusive MAIN L/R. |
| B02 | Alta | Aplicar preset Vocal em DCA3 altera o HPF do AUX1 de 30 para 95 Hz. DCA é convertido para grupo de saída e canal zero. | `src/model.rs:3407`, `apply_channel_preset` | DCA não tem EQ/pré próprio: recusar preset nesse destino ou oferecer aplicação explícita aos membros. |
| B03 | Alta | Preset de dinâmica no FX1 muda o threshold do compressor do CH1 de -40 para -18 dB. | `src/model.rs:2102`, `apply_dynamics_preset`; `src/ui/mod.rs:2004` | Definir capacidades de FX/entrada/saída/DCA e nunca substituir um tipo pelo grupo 1. Ocultar controles indisponíveis. |
| B04 | Alta | Cena binária com byte alterado e CRC divergente é aceita. O comentário promete verificação, mas `decode_scene_block` apenas lê o tamanho e os registradores. | `src/protocol.rs:244` | Conferir CRC antes de aceitar; manter arquivo inválido intacto e retornar erro específico. |
| B05 | Alta | Importar e exportar `.scn` AX24E muda um roteamento personalizado em `0xB2F` de 10 para 1. Registros exclusivos do firmware novo são descartados na importação e reconstruídos com valores padrão na exportação. | `src/protocol.rs:84`, `:362`, `:414` | Preservar a imagem completa e os metadados do firmware; editar somente parâmetros conhecidos. Não anunciar roundtrip sem perdas antes disso. |
| B06 | Alta | Arquivo `.scn` com somente 100 repetições do registrador zero é aceito; os demais parâmetros vêm de valores padrão. Não há contagem de registradores únicos nem validação completa do esquema. | `src/protocol.rs:362` | Parsear JSON com biblioteca apropriada; validar esquema, tamanho, cobertura, duplicatas, identificadores e valores. |
| B07 | Média | Sem áudio/RTA real e com todos os bins em -85 dB, o anti-feedback substitui a última banda de EQ por um corte de -9 dB em 120 Hz. | `src/model.rs:3256` | Recusar silêncio/dados antigos; detectar pico persistente compatível com feedback e preservar a banda anterior. Selecionar canal/bus de origem corretamente. |
| B08 | Média | AutoMix calcula atenuações diferentes para dois microfones, mas os registradores e faders efetivos permanecem idênticos. O valor calculado não é consumido pelo caminho de mixagem. | `src/model.rs:3030`; busca de `automix_atten_db` em `src/` | Projetar aplicação real da atenuação com ganho base preservado; documentar sua relação com AUX, fader e reconexão. |
| B09 | Média | Resposta de VU com os dois bytes em zero — 0 dB no formato assinado usado pelo próprio código — é descartada por `if val != 0`; medidor continua em -90 dB. | `src/model.rs:2668` | Distinguir falta de resposta de uma amostra válida de 0 dB e marcar frescor por canal. Validar o formato na mesa física. |

## Mais dois problemas constatados na leitura, sem reprodução da interface/hardware

- **B10 — Gate de saída aponta para CH1:** em `src/ui/mod.rs:1851`, qualquer grupo diferente de entrada usa `c_ch = 0` e os controles chamam `input_gate_*`. Ajustar o gate na página de AUX/FX/DCA pode alterar a entrada CH1. Validar o caminho UI e retirar o gate onde o hardware não o oferece.
- **B11 — preset.bin inválido pode ser sobrescrito:** `src/protocol.rs:256` recria e grava padrões quando o arquivo tem tamanho inesperado ou não pode ser lido. Preservar o original, relatar a falha e criar novo arquivo apenas com ação explícita; usar gravação atômica e backup.

## Regressão da primeira rodada corrigida durante a auditoria

- A solicitação de recall ao vivo não atualizava `active_scene_idx`, podendo fazer um Save posterior usar o slot anterior.
- Corrigido em `8ae7232`: o slot solicitado passa a ser selecionado; a interface continua informando solicitação, sem prometer confirmação da mesa. Adicionada asserção ao teste existente de recall ao vivo.
- [Commit da correção](https://github.com/felioxzarabo/Axios/commit/8ae7232).
- A prévia inicialmente instalada foi compilada de `71812c2`; esta correção posterior exige novo binário. Nenhum teste em hardware foi feito.

## Pendências anteriores que continuam válidas

- Auto-Gain usa amostra instantânea e define +24 dB em silêncio.
- Atualizador não verifica assinatura/autenticidade do binário.
- TCP/reconexão, confirmação de ACK e filas de comandos precisam de testes de integração adicionais.
- As implementações C++ e Android não receberam os fixes Rust.

## Avaliação por dimensão

| Dimensão | Avaliação |
| --- | --- |
| Correção | Prioridade alta: há operações que atingem canais diferentes do selecionado e cenas que perdem informação. |
| Segurança | Persistem risco na atualização e ausência de autorização multiusuário; o modo monitor local não é um sistema de permissões. |
| Desempenho | Não foram feitos benchmarks; não há evidência suficiente para afirmar problemas de desempenho nesta revisão. |
| Manutenção | Testes existentes compilam e passam, mas não cobriam os casos acima. Há três implementações independentes que podem divergir. |

Pontos positivos: protocolo com validação de CRC nos frames de rede, simulação offline, rotinas de teste reaproveitáveis e CI Windows/Linux. Os problemas podem ser isolados em testes antes de tocar no hardware.

Ordem sugerida: B01–B03/B10 (canal errado), B04–B06/B11 (integridade de cenas), Auto-Gain/anti-feedback e depois AutoMix/VU. A feature de admin por músico está detalhada em `BACKLOG.md`.
