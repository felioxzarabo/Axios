# Correções — rodada 2 (Rust)

Código: `1f4b471`, branch `fix/channel-scene-integrity`.

[Validação Windows/Linux](https://github.com/felioxzarabo/Axios/actions/runs/49592256688): **31 testes aprovados em cada sistema**, nenhuma falha ou teste ignorado; compilação release aprovada nos dois sistemas.

## Comportamento corrigido

- Cópia de saída limitada aos parâmetros do destino, sem invadir o AUX vizinho. Testados todos os pares entre as dez saídas.
- Presets de DCA recusados; dinâmica de FX/DCA não redireciona para CH1. Gate e mandadas de entrada não aparecem como controles de saída.
- Cenas binárias exigem tamanho exato e CRC válido. `.scn` usa parser JSON, valida cabeçalhos, cobertura completa, índices, duplicatas e sintaxe hexadecimal.
- Importação/exportação preserva todos os registradores do firmware e metadados desconhecidos. Arquivos acompanhantes por cena preservam a origem ao reabrir o aplicativo.
- Leitura ao vivo captura também registradores que a interface não interpreta. Exportar/salvar aguarda a imagem completa; nova solicitação de cena invalida a captura anterior.
- `preset.bin` inválido fica intacto. Gravações completas usam arquivo temporário, flush e substituição, com backup do arquivo válido anterior. Falhas de gravação/backup são informadas.
- Notch recusa silêncio, dados antigos e destinos sem EQ compatível; alterações válidas podem ser desfeitas.
- VU aceita leitura válida de 0 dB.
- Auto-Gain preserva o ganho no silêncio, exige janela recente de amostras do próprio canal quando conectado e limita a mudança a 6 dB por acionamento.
- AutoMix aplica a atenuação ao DSP de áudio multitrack **local**, preservando o ganho base e restaurando-o ao desligar. A interface identifica esse alcance.

## Arquivos de cena

- `preset.bin`: banco compatível com o formato existente.
- `preset.bin.bak`: cópia válida anterior à última gravação.
- `preset.backup.bin`: backup de operação.
- `preset.scene01.scn` até `preset.scene16.scn`: origem completa das cenas importadas/salvas, incluindo campos ainda não interpretados.
- `*.scn.bak`: origem anterior preservada ao limpar uma origem associada.

Ao copiar uma sessão para outro computador, levar os arquivos acompanhantes junto do `preset.bin`; eles conservam os parâmetros exclusivos do firmware novo.

## Limites

- **AutoMix físico permanece indisponível:** não foi ligado um algoritmo experimental aos faders da mesa. É preciso validar a etapa de medição do VU e o mecanismo de ganho no hardware antes de habilitá-lo.
- O notch assistido usa o pico do RTA; não equivale a um detector certificado de feedback.
- Testes são offline; não houve validação sonora ou de protocolo em Axios física.
- A implementação C++ e o app Android continuam fora desta rodada. O atualizador autenticado, ACKs e Recall Safe físico seguem no backlog.

Os diagnósticos antigos foram substituídos por testes que exigem o comportamento correto em `src/bug_regressions.rs` e nos testes de cenas em `src/protocol.rs`.
