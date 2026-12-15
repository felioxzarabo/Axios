# Monitor pessoal — primeira revisão

Branch: `feature/personal-monitor-ui`.

## Aplicativo Rust

Tela redesenhada com bancos de canais, faders verticais em telas largas, controles compactos em telas estreitas, leitura em dB, ajuste de 1 dB e canal próprio fixo. Pausar um envio guarda seu nível e permite retomá-lo. Esses controles atuam no AUX atribuído; não acionam mute global do canal. O bloqueio local da interface não substitui autenticação multiusuário.

Compilação e testes Windows/Linux aprovados: https://github.com/felioxzarabo/Axios/actions/runs/49595885910 . Sem validação com mesa física nesta rodada.

## Protótipo web

Abra `monitor-web/index.html` no navegador. É uma demonstração independente com fontes fictícias, grupos, busca, bancos, controles de toque e canal próprio fixo. Valores são guardados somente no navegador. Não conecta à mesa e não implementa acesso de músicos.

Conferido no Chromium com larguras de 320 e 390 pixels sem transbordamento horizontal da página; conferidos ajuste de 1 dB, pausa e restauração. Ainda requer teste em dispositivos Android e iPhone/Safari reais.

O Rust atual é desktop. O projeto Android existente é separado e não recebeu estas alterações. Não há aplicativo iOS nesta implementação. Para uso real nos dois sistemas, falta implementar servidor local Rust, transporte web, sessões por músico, autorização de cada comando por AUX, revogação e reconexão. A atribuição de AUX deve ser validada no servidor, nunca apenas escondida na tela.

## Referência

Consultadas as telas públicas e a documentação do AX Control: https://www.axcontrol.com.br/ e https://www.axcontrol.com.br/faq . Foram aproveitados conceitos de organização (canal próprio fixo, agrupamento, controles adequados à orientação), sem copiar imagens ou recursos proprietários.
