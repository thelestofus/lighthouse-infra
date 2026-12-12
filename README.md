# Lighthouse Infra

| Componente | Arquivos |
| --- | --- |
| PostgreSQL 17 | [Writer](postgres/compose.yaml), [reader](reader/compose.yaml), [replicação](reader/start) |
| Backup e recuperação do PostgreSQL | [Backup físico e receptor de WAL](recovery/compose.yaml), [timer diário](recovery/hackathon-base-backup.timer), [teste de recuperação](recovery/test-pitr) |
| Redis e Sentinel | [Compose](cache/compose.yaml), [configuração por host](cache/start) |
| RabbitMQ | [Nó da plataforma](platform/compose.yaml), [demais nós](broker/compose.yaml), [configuração do cluster](broker/start) |
| Prometheus, Grafana, Loki e Blackbox Exporter | [Compose da plataforma](platform/compose.yaml), [coleta de métricas](platform/prometheus.yml), [alertas](platform/alerts.yml), [métricas das cinco VMs](node-metrics/README.md) |
| Entrada HTTPS | [HAProxy](gateway/haproxy.cfg), [Nginx](edge/nginx.conf) |
| Terraform | [Rede e volumes da plataforma](platform/terraform/main.tf), [Garage](garage/terraform/main.tf) |
| Desenvolvimento local | [Compose com PostgreSQL, Redis, RabbitMQ e Keycloak](local/compose.yaml), [variáveis de ambiente](local/.env.example), [inicialização](local/bootstrap) |

As cinco VMs já existem. Docker Compose declara os processos de cada host. O Terraform gerencia a rede Docker e quatro volumes persistentes da plataforma na vm04. O state fica em `~/hackathon/platform/terraform/terraform.tfstate` nessa máquina. Guarde uma cópia protegida antes de manutenção da vm04.

| Host | Endereço privado | Papel instalado |
| --- | --- | --- |
| vm01 | 10.208.1.11 | RabbitMQ, Redis Sentinel e entrada HTTPS. Imagem do Keycloak disponível. |
| vm02 | 10.208.1.24 | Reservada para aplicação. Imagem do Keycloak disponível. |
| vm03 | 10.208.1.40 | RabbitMQ e segunda entrada HTTPS. |
| vm04 | 10.208.1.35 | Entrada fixa HAProxy, reader PostgreSQL, Redis primário, Sentinel, RabbitMQ, Prometheus, Loki, Grafana e backups do PostgreSQL. |
| vs01 | 10.208.1.5 | PostgreSQL 17 writer, réplica Redis e Sentinel. |

## Plataforma na vm04

Execute no diretório `platform` da vm04. O plano esperado para instalação inicial cria uma rede e quatro volumes. Confira o plano antes de aplicar. O segundo plano deve retornar código zero.

```sh
sudo ./trust-edges "$VM01_TLS_SHA256" "$VM03_TLS_SHA256"
sudo ./prepare
sudo ./tf init -lockfile=readonly
sudo ./tf plan -out=platform.tfplan
sudo ./tf apply platform.tfplan
sudo ./tf plan -detailed-exitcode
sudo docker compose up -d --wait
sudo docker compose ps
```

Obtenha os fingerprints diretamente de cada host com `sudo openssl x509 -in /etc/hackathon-edge/tls/certificate.pem -noout -fingerprint -sha256`. Passe os valores hexadecimais, com os dois-pontos, ao script de confiança.

O Compose fixa as imagens de serviço por digest. Os endpoints administrativos da plataforma escutam no loopback. Na vm04, Grafana atende em `http://127.0.0.1:3000` e Prometheus em `http://127.0.0.1:9090`. A senha do Grafana fica em `/etc/hackathon-platform/grafana-password`. Loki usa a rede privada dos containers. A retenção configurada é de sete dias. Prometheus também tem limite de 8 GB. Quatro alvos coletam métricas da plataforma. O Blackbox Exporter testa as duas entradas via HTTPS com certificado verificado. Também verifica as portas privadas do gateway, writer, reader, Redis, Sentinel, três brokers e SSH da vm02. Prometheus avalia as regras de indisponibilidade em alerts.yml. Coleta dos logs das aplicações e envio de alertas exigem configuração no deploy da aplicação.

RabbitMQ aceita AMQPS em 10.208.1.35:5671. O listener sem TLS do host está restrito ao loopback. Para ligar os workers, distribuir o certificado confiável e provisionar o vhost e os usuários específicos da aplicação. O cluster possui três membros e usa quorum queues por padrão no vhost /.

## Entrada fixa da intranet

A vm04 termina HTTPS em 10.208.1.35:443. O HAProxy testa /healthz nas vm01 e vm03 e verifica o certificado e a identidade de cada uma. Se a vm04 cair, o endereço fixo fica indisponível. A mesma limitação se aplica se faltar a rota da intranet até esse IP.

Depois de preparar as duas entradas e a confiança dos certificados com platform/trust-edges, execute sudo ./start no diretório gateway da vm04. Para confiar no certificado de ensaio, distribua apenas /etc/hackathon-gateway/public.crt após verificar sua impressão digital. Troque o certificado antes do vencimento em 90 dias. Para reverter apenas o proxy, execute sudo docker compose down no diretório gateway.

## Entradas privadas

Execute `sudo ./start` em `edge` na vm01 e na vm03. Cada host gera um certificado de ensaio próprio, válido por 90 dias. O script preserva o certificado em reexecuções. A configuração serve `/healthz` e devolve 503 nas rotas de aplicação até existirem os serviços. O frontend e a API ainda não possuem imagens.

Para testar no próprio host, escolha o IP correspondente.

```sh
sudo curl --fail --cacert /etc/hackathon-edge/tls/certificate.pem https://10.208.1.11/healthz
```

Para o login definitivo, definir um hostname sob domínio controlado pelo time com resolução pela intranet, certificado confiável pelos clientes e caminho de entrada redundante. Cadastrar os callbacks HTTPS no Google e na Microsoft. A imagem Keycloak está preparada nas vm01 e vm02. O realm, o cluster e os clientes OAuth ainda precisam ser implantados.

## Backup e recuperação

O writer original mantém seu volume. O manifesto postgres/compose.yaml referencia explicitamente o volume existente e o digest da imagem em execução. O arquivo `postgres/prepare-backup` prepara TLS e a conta de replicação na vs01. A vm04 autentica o servidor com o certificado e a senha específica de backup. Credenciais ficam nos diretórios privados `/etc/hackathon-postgres-backup` na origem e `/etc/hackathon-recovery` no destino. A chave TLS privada do writer permanece na origem e nas cópias físicas do cluster.

A instalação na vm04 usa `recovery/import-credentials` depois de conferir a chave SSH da origem e `sudo recovery/prepare`. O serviço `hackathon-base-backup` faz backup físico e roda `pg_verifybackup`. O timer agenda a execução diária às 02h15 UTC. O container `wal` transmite os registros de transação continuamente para `/var/lib/hackathon-backups/wal` via TLS. Os backups completos ficam em `/var/lib/hackathon-backups/base`. A limpeza de cópias antigas ocorre após um novo backup verificado. O limite de retenção do slot no writer é 4 GB. Se o receptor ficar indisponível e exceder o limite, investigar o slot e restabelecer uma cadeia íntegra com novo backup.

```sh
systemctl list-timers hackathon-base-backup.timer
sudo systemctl start hackathon-base-backup
sudo journalctl -u hackathon-base-backup --since today
sudo docker compose -f /opt/hackathon-recovery/compose.yaml ps
```

O ensaio de PITR usa uma base anterior ao ponto de restauração e precisa do segmento WAL completo que contém o ponto. Execute `/opt/hackathon-recovery/test-pitr BASE PONTO IDENTIFICADOR` como root na vm04. O ensaio inicia outra instância sem rede, verifica o identificador e a pausa no ponto solicitado e remove apenas seu container e volume temporários. O script `backup/test-restore` testa separadamente um backup integral em tar. As cópias estão no mesmo ambiente Azure. A perda simultânea da vs01 e dos backups na vm04 exige uma cópia em outro domínio de falha.

## Entrega

O [workflow de infraestrutura](.github/workflows/infra.yml) valida Terraform, Compose e sintaxe dos scripts a cada push e pull request. O deploy das aplicações fica no [lighthouse-deploy](https://github.com/thelestofus/lighthouse-deploy). Para rollback dos serviços, restaurar a configuração anterior com seu digest e verificar saúde antes de atualizar o segundo host.

## Replicação e endereços privados

| Serviço | Conexão dos clientes | Comportamento em falha |
| --- | --- | --- |
| Escrita PostgreSQL | 10.208.1.5:5432 | Writer único. Promoção do standby exige isolar o writer anterior. |
| Leitura PostgreSQL | 10.208.1.35:5432 | Hot standby com TLS e replicação assíncrona. Leituras podem atrasar. |
| Redis | Sentinel hackathon-cache em 10.208.1.11, 10.208.1.35 e 10.208.1.5, porta TLS 26379 | Dois dos três Sentinels podem eleger o nó sobrevivente. O cliente consulta Sentinel para descobrir o primário atual na porta TLS 6379. Replicação assíncrona pode perder escritas recentes. |
| RabbitMQ | AMQPS na porta 5671 em 10.208.1.11, 10.208.1.40 e 10.208.1.35 | Uma quorum queue com três membros opera com dois disponíveis. Configurar reconexão aos três endereços, publisher confirms e ACK manual. |

O PostgreSQL reader e o receptor de WAL usam slots separados. Execute reader/prepare-slot.sql no writer e sudo reader/start na vm04 para criar o reader a partir de uma cópia verificada. O diretório /var/lib/hackathon-reader/data é independente dos backups. Para verificar, consulte pg_is_in_recovery() no reader e pg_stat_replication no writer. O certificado do reader fica em /etc/hackathon-reader/server.crt.

Na vm04, redundancy/prepare-secrets prepara credenciais por serviço e certificados por host. Proteja /etc/hackathon-redundancy e mantenha cópia administrativa das autoridades certificadoras. Nos demais hosts, redundancy/import-node recebe apenas o material do host corrente por SSH com a chave da vm04 previamente verificada. Na vm04, use os scripts da árvore em ~/hackathon. Nos peers, o import instala os scripts dentro de /etc/hackathon-redundancy/NOME_CURTO/.

Execute cache/start na vm04, vs01 e vm01. O primário inicial fica na vm04 e a réplica na vs01. Os testes usam uma chave temporária com expiração. O serviço Redis mantém AOF com fsync por segundo, teto lógico de 256 MB e limite de container de 768 MB por nó de dados. Preserve a configuração gravada por Sentinel nos hosts após uma promoção.

Execute broker/start primeiro na vm04 e depois na vm01 e na vm03, um host por vez. Após validar os três nós, broker/queue-default define quorum como padrão para novas filas no vhost /. A conexão entre brokers usa TLS mútuo e cookie compartilhado. O listener AMQPS original da vm04 mantém seu certificado anterior. Os peers usam a autoridade em /etc/hackathon-broker/ca.crt. Distribua aos clientes a confiança nos certificados dos três endpoints. Os usuários de aplicação e as permissões de fila serão definidos com a aplicação.

O ensaio tests/run-quorum publica uma mensagem persistente confirmada em uma fila de teste. A operação consume roda em outro membro com o líder original parado, confere o conteúdo, envia ACK e remove a fila temporária. Restrinja o ensaio ao ambiente do grupo. A entrada HTTPS continua dependente da vm04 mesmo quando Redis e RabbitMQ sobrevivem à perda desse host.

## Garage nas vm01, vm02 e vm03

O Garage 2.6.0 está instalado nas três VMs. O layout versão 1 mantém três réplicas e oferece 20 GiB úteis. Após a instalação, o plano retornou zero nas três VMs. Um objeto gravado pela vm01 foi lido e conferido pelos três endpoints locais.

O diretório `garage` contém o Terraform de um nó. Execute no host correspondente, em um diretório persistente exclusivo. Preserve o state em `garage/terraform` de cada máquina. Antes do primeiro plano, instale o mesmo segredo RPC de 32 bytes em hexadecimal nos três hosts em `/etc/hackathon-garage/rpc-secret`, legível apenas pelo root. Guarde uma cópia protegida. A configuração monta o arquivo no container.

```sh
cd garage
node=$(hostname -s)
sudo ./tf init -lockfile=readonly
sudo ./tf plan -var="node=${node##*-}" -out=garage.tfplan
sudo ./tf apply garage.tfplan
sudo ./tf plan -var="node=${node##*-}" -detailed-exitcode
sudo docker exec hackathon-garage /garage node id
```

Na criação inicial, use `/garage node connect ID@IP:3901` dentro do container para conectar os peers pelos IDs retornados. Confira os três IDs em `/garage status`. Atribua cada ID à sua zona de host com `/garage layout assign -z NOME_DA_VM -c 20GiB ID`. Revise `/garage layout show` e aplique a versão indicada com `/garage layout apply --version VERSAO`. Os 20 GiB por nó definem a capacidade anunciada para alocação. O sistema de arquivos é compartilhado com o Docker e exige monitoramento de espaço livre.

A API S3 escuta no loopback de cada host, porta 3900. Para uso por clientes em outras VMs, prepare uma entrada interna com TLS. Verifique a saúde dos três nós e a escrita e leitura de um objeto por nós distintos antes de liberar o serviço. Para interromper o serviço preservando dados e metadados, pare seus containers. O backup de objetos exige uma cópia independente dos volumes das três VMs.

## Redis do Lighthouse na vm02

O Integrations usa um Redis próprio para limitar as perguntas à IA. O diretório `lighthouse-cache` contém o Terraform da rede interna `lighthouse-cache` e do container `lighthouse-redis`. O Redis não grava em disco e não publica portas. A perda do conteúdo apenas zera os contadores de limite. Execute na vm02, em um diretório persistente, e preserve o state em `lighthouse-cache/terraform`. Na instalação atual, o diretório fica em `/opt/lighthouse-infra/lighthouse-cache`.

```sh
cd lighthouse-cache
sudo ./tf init -lockfile=readonly
sudo ./tf plan -out=cache.tfplan
sudo ./tf apply cache.tfplan
sudo ./tf plan -detailed-exitcode
```

O Compose da aplicação liga o Integrations à rede externa `lighthouse-cache` e define `LIGHTHOUSE_REDIS_HOST=lighthouse-redis`.
