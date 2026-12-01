# 💊 Farmácia HBR — Catálogo e pedidos online

Aplicação acadêmica de uma farmácia virtual com **Flask e MySQL**. Reúne catálogo de produtos, carrinho em sessão, cadastro de clientes, endereços e um fluxo de pagamento simulado.

## Funcionalidades

- Catálogo com busca por nome ou marca e página de detalhes.
- Cadastro, login e logout de clientes.
- Carrinho com inclusão, remoção e alteração de quantidades inteiras positivas.
- Registro de pedidos e endereço de entrega.
- Histórico de pedidos do cliente.
- Confirmação de pagamento simulada, sem integração com uma operadora.
- Cadastro e edição de produtos por administradores, com upload de imagens.
- Atualização do estoque durante a finalização do pedido.

## Tecnologias

| Camada | Ferramentas |
| --- | --- |
| Back-end | Python, Flask, Flask-MySQLdb |
| Persistência | MySQL, consultas SQL via MySQLdb |
| Interface | HTML, Jinja2 e arquivos de template |
| Sessões e uploads | Sessão do Flask, Werkzeug |

## Como executar

### 1. Preparar o ambiente

Tenha Python, pip, Git e MySQL instalados.

```bash
git clone https://github.com/Loadingzs/Conict.git
cd Conict
python -m venv .venv
```

No PowerShell, ative com `.\.venv\Scripts\Activate.ps1`. No Linux/macOS, use `source .venv/bin/activate`.

```bash
python -m pip install flask flask-mysqldb
```

`Flask-MySQLdb` depende de `mysqlclient`. Se a instalação falhar, confira os requisitos nativos de compilação e bibliotecas cliente do MySQL no seu sistema.

### 2. Criar o banco

Na raiz do projeto, abra o cliente MySQL:

```bash
mysql -u root -p
```

Dentro do cliente:

```sql
SOURCE Conict.sql;
```

O script cria o banco `sistema_farmacia`, tabelas, produtos iniciais e as colunas adicionais `imagem` e `tipo`. Execute-o em uma base nova: o script contém operações que não são idempotentes.

### 3. Configurar e iniciar

Em `main.py`, ajuste `MYSQL_HOST`, `MYSQL_USER` e `MYSQL_DB` para seu ambiente.
A senha do MySQL é lida de `MYSQL_PASSWORD`; a chave de sessão é lida de
`FLASK_SECRET_KEY`. Configure essas variáveis antes de iniciar a aplicação.
Exemplo no PowerShell, substituindo os marcadores pelos valores do seu ambiente:

```powershell
$env:MYSQL_PASSWORD = "SUA_SENHA_MYSQL"
$env:FLASK_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
```

Se a chave de sessão não for definida, é gerada uma chave temporária; nesse caso, reiniciar
o processo invalida as sessões. Para manter as sessões entre reinícios, reutilize uma chave
própria protegida no ambiente. A senha não definida fica vazia. Não grave valores reais no Git.

```bash
python main.py
```

Abra <http://localhost:5000> e crie uma conta em `/cadastro`.

Para testar o painel administrativo, altere o tipo de uma conta de teste no banco:

```sql
UPDATE clientes SET tipo = 'admin' WHERE email = 'seu-email-de-teste@example.com';
```

Saia da sessão e entre novamente para carregar o novo perfil.

## Estrutura

```text
Conict/
├── main.py             # Rotas, sessões, consultas SQL e uploads
├── Conict.sql          # Estrutura e dados iniciais
├── templates/          # Catálogo, autenticação, pedidos e administração
└── static/uploads/     # Imagens de produtos
```

## Roteiro de verificação

1. Cadastre um cliente e faça login.
2. Busque um produto, abra os detalhes e adicione-o ao carrinho.
3. Altere a quantidade e conclua o pedido com endereço.
4. Confirme o pagamento simulado e consulte `/meus-pedidos`.
5. Com a conta administrativa, cadastre e edite um produto.

## Testes sem MySQL

Com o ambiente virtual ativado, instale a dependência de teste e execute:

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
```

Os 10 testes do carrinho usam sessões sintéticas e bloqueiam qualquer conexão ao MySQL. Cobrem
quantidades negativas, zero, frações, booleanos, valores fora do `INT` do banco, JSON inválido,
IDs inválidos, sessão não autenticada e atualização dos totais. Inteiros em texto continuam
aceitos para manter o funcionamento do campo de quantidade da interface. Entradas rejeitadas
não alteram o carrinho. Não é necessário instalar Flask-MySQLdb para executar esses testes;
o adaptador é substituído apenas no ambiente de teste. Isso não valida estoque nem a integração
do checkout com o banco.

Os sete testes do endereço de pagamento usam SQL real em um modelo reduzido de SQLite
em memória. Verificam que pedidos de outros clientes, inexistentes ou inválidos não alteram
endereço, pedido, estoque ou carrinho, além do fluxo autorizado e do rollback em falhas.
O modelo não cria banco persistente nem conecta ao MySQL; não substitui uma integração
com esse servidor ou testes de concorrência do estoque.

## Estado atual

O projeto usa sessões do Flask e SQL direto; não utiliza Flask-Login nem SQLAlchemy. As senhas de clientes ainda são comparadas e armazenadas em texto simples. A aplicação é um protótipo de estudo: hash de senhas, validações de estoque, proteção dos formulários e ampliação da cobertura automatizada são próximos passos.

## Autor

**Maykon Dias** · [GitHub](https://github.com/Loadingzs) · [LinkedIn](https://www.linkedin.com/in/maykondias/)
