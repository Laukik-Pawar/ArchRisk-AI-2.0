# Bank of Anthos

**Bank of Anthos** is a sample HTTP-based web app that simulates a bank's payment processing network, allowing users to create artificial bank accounts and complete transactions.

Google uses this application to demonstrate how developers can modernize enterprise applications using Google Cloud products, including: [Google Kubernetes Engine (GKE)](https://cloud.google.com/kubernetes-engine), [Anthos Service Mesh (ASM)](https://cloud.google.com/anthos/service-mesh), [Anthos Config Management (ACM)](https://cloud.google.com/anthos/config-management), [Migrate to Containers](https://cloud.google.com/migrate/containers), [Spring Cloud GCP](https://spring.io/projects/spring-cloud-gcp), [Cloud Operations](https://cloud.google.com/products/operations), [Cloud SQL](https://cloud.google.com/sql/docs), [Cloud Build](https://cloud.google.com/build), and [Cloud Deploy](https://cloud.google.com/deploy). This application works on any Kubernetes cluster.

If you are using Bank of Anthos, please ★Star this repository to show your interest!

**Note to Googlers:** Please fill out the form at [go/bank-of-anthos-form](https://goto2.corp.google.com/bank-of-anthos-form).

## Service architecture

| Service                                                 | Language      | Description                                                                                                                                  |
| ------------------------------------------------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| [frontend](/src/frontend)                              | Python        | Exposes an HTTP server to serve the website. Contains login page, signup page, and home page.                                                |
| [ledger-writer](/src/ledger/ledgerwriter)              | Java          | Accepts and validates incoming transactions before writing them to the ledger.                                                               |
| [balance-reader](/src/ledger/balancereader)            | Java          | Provides efficient readable cache of user balances, as read from `ledger-db`.                                                                |
| [transaction-history](/src/ledger/transactionhistory)  | Java          | Provides efficient readable cache of past transactions, as read from `ledger-db`.                                                            |
| [ledger-db](/src/ledger/ledger-db)                     | PostgreSQL    | Ledger of all transactions. Option to pre-populate with transactions for demo users.                                                         |
| [user-service](/src/accounts/userservice)              | Python        | Manages user accounts and authentication. Signs JWTs used for authentication by other services.                                              |
| [contacts](/src/accounts/contacts)                     | Python        | Stores list of other accounts associated with a user. Used for drop down in "Send Payment" and "Deposit" forms.                              |
| [accounts-db](/src/accounts/accounts-db)               | PostgreSQL    | Database for user accounts and associated data. Option to pre-populate with demo users.                                                      |
| [loadgenerator](/src/loadgenerator)                    | Python/Locust | Continuously sends requests imitating users to the frontend. Periodically creates new accounts and simulates transactions between them.      |

## Service README: frontend

### Frontend Service

The frontend service manages the user-facing web interface for the application.

Implemented in Python with Flask.

### Endpoints

| Endpoint   | Type  | Auth? | Description                                                                               |
| ---------- | ----- | ----- | ----------------------------------------------------------------------------------------- |
| `/`        | GET   | 🔒    |  Renders `/home` or `/login` based on authentication status. Must always return 200       |
| `/deposit` | POST  | 🔒    |  Submits a new external deposit transaction to `ledgerwriter`                             |
| `/home`    | GET   | 🔒    |  Renders homepage if authenticated Otherwise redirects to `/login`                        |
| `/login`   | GET   |       |  Renders login page if not authenticated. Otherwise redirects to `/home`                  |
| `/login`   | POST  |       |  Submits login request to `userservice`                                                   |
| `/logout`  | POST  | 🔒    | delete local authentication token and redirect to `/login`                                |
| `/payment` | POST  | 🔒    |  Submits a new internal payment transaction to `ledgerwriter`                             |
| `/ready`   | GET   |       |  Readiness probe endpoint.                                                                |
| `/signup`  | GET   |       |  Renders signup page if not authenticated. Otherwise redirects to `/home`                 |
| `/signup`  | POST  |       |  Submits new user signup request to `userservice`                                         |
| `/version` | GET   |       |  Returns the contents of `$VERSION`                                                       |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `SCHEME`
  - the URL scheme to use on redirects (http or https)
- `DEFAULT_USERNAME`
  - a string to pre-populate the "username" field. Optional
- `DEFAULT_PASSWORD`
  - a string to pre-populate the "password" field. Optional
- `BANK_NAME`
  - a string that will be shown in the navbar to indicate the name of the bank. Optional, defaults to `Bank of Anthos`
- `CYMBAL_LOGO`
  - boolean, set to `true` to toggle the CymbalBank logo and name. Defaults to `false`.
- `ENV_PLATFORM`
  - a string to customize the platform banner depending on where application is running. Available options [alibaba, aws, azure, gcp, local, onprem]

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `service-api-config`:
  - `TRANSACTIONS_API_ADDR`
    - the address and port of the `ledgerwriter` service
  - `BALANCES_API_ADDR`
    - the address and port of the `balancereader` service
  - `HISTORY_API_ADDR`
    - the address and port of the `transactionhistory` service
  - `CONTACTS_API_ADDR`
    - the address and port of the `contacts` service
  - `USERSERVICE_API_ADDR`
    - the address and port of the `userservice`

### Kubernetes Resources

- [deployments/frontend](/kubernetes-manifests/frontend.yaml)
- [service/frontend](/kubernetes-manifests/frontend.yaml)

## Service README: ledger-writer

### Ledger Writer Service

The ledger writer service accepts and validates incoming transactions before writing them to the ledger.

Implemented in Java with Spring Boot.

### Endpoints

| Endpoint           | Type  | Auth? | Description                                          |
| ------------------ | ----- | ----- | ---------------------------------------------------- |
| `/ready`           | GET   |       |  Readiness probe endpoint.                           |
| `/transactions`    | POST  | 🔒    |  Submits a transaction to be appended to the ledger. |
| `/version`         | GET   |       |  Returns the contents of `$VERSION`                  |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `JVM_OPTS`
  - settings for the JVM. Used to obey container memory limits
- `LOG_LEVEL`
  - the service-wide [log level](https://logging.apache.org/log4j/2.x/manual/customloglevels.html) (default: INFO)
  
- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `service-api-config`
  - `BALANCES_API_ADDR`
    - the address and port of the `balancereader` service

- ConfigMap `ledger-db-config`:
  - `SPRING_DATASOURCE_URL`
    - URL of the `ledger-db` service
  - `SPRING_DATASOURCE_USERNAME`
    - username for the `ledger-db` database
  - `SPRING_DATASOURCE_PASSWORD`
    - password for the `ledger-db` database

### Kubernetes Resources

- [deployments/ledgerwriter](/kubernetes-manifests/ledger-writer.yaml)
- [service/ledgerwriter](/kubernetes-manifests/ledger-writer.yaml)

## Service README: balance-reader

### Balance Reader Service

The balance reader service provides an efficient readable cache of user balances, as read from the `ledger-db`.

The `ledger-db` service holds the source of truth for the system.
The `balance-reader` reads and caches data from the `ledger-db`, but may be out of date when under heavy load.

Implemented in Java with Spring Boot and Guava.

### Endpoints

| Endpoint                | Type  | Auth? | Description                                                             |
| ----------------------- | ----- | ----- | ----------------------------------------------------------------------- |
| `/balances/<accountid>` | GET   | 🔒    |  Get the account balance iff owned by the currently authenticated user. |
| `/healthy`              | GET   |       |  Liveness probe endpoint. Monitors health of background thread.         |
| `/ready`                | GET   |       |  Readiness probe endpoint.                                              |
| `/version`              | GET   |       |  Returns the contents of `$VERSION`                                     |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `POLL_MS`
  - the number of milliseconds to wait in between polls to `ledger-db`
  - optional. Defaults to 100
- `CACHE_SIZE`
  - the max number of account balances to store in the cache
  - optional. Defaults to 1,000,000
- `JVM_OPTS`
  - settings for the JVM. Used to obey container memory limits
- `LOG_LEVEL`
  - service level [log level](https://logging.apache.org/log4j/2.x/manual/customloglevels.html)

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `ledger-db-config`:
  - `SPRING_DATASOURCE_URL`
    - URL of the `ledger-db` service
  - `SPRING_DATASOURCE_USERNAME`
    - username for the `ledger-db` database
  - `SPRING_DATASOURCE_PASSWORD`
    - password for the `ledger-db` database

### Kubernetes Resources

- [deployments/balancereader](/kubernetes-manifests/balance-reader.yaml)
- [service/balancereader](/kubernetes-manifests/balance-reader.yaml)

## Service README: transaction-history

### Transaction History Service

The transaction history service provides an efficient readable cache of past transactions, as read from the `ledger-db`.

The `ledger-db` service holds the source of truth for the system.
The `transaction-history`  reads and caches data from the `ledger-db`, but may be out of date when under heavy load.

Implemented in Java with Spring Boot and Guava.

### Endpoints

| Endpoint                    | Type  | Auth? | Description                                                                   |
| --------------------------- | ----- | ----- | ----------------------------------------------------------------------------- |
| `/healthy`                  | GET   |       |  Liveness probe endpoint. Monitors health of background thread.               |
| `/ready`                    | GET   |       |  Readiness probe endpoint.                                                    |
| `/transactions/<accountid>` | GET   | 🔒    |  Return the account transaction list iff authenticated to access the account. |
| `/version`                  | GET   |       |  Returns the contents of `$VERSION`                                           |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `POLL_MS`
  - the number of milliseconds to wait in between polls to `ledger-db`
  - optional. Defaults to 100
- `CACHE_SIZE`
  - the max number of history lists to store in the cache
  - optional. Defaults to 1,000
- `CACHE_MINUTES`
  - the expiry time for the cache in minutes
  - optional. Defaults to 60
- `HISTORY_LIMIT`
  - the number of past transactions to store for each user
  - optional. Defaults to 100
- `JVM_OPTS`
  - settings for the JVM. Used to obey container memory limits
- `EXTRA_LATENCY_MILLIS`
  - add fake extra latency in milliseconds to transaction history requests
- `LOG_LEVEL`
  - service level [log level](https://logging.apache.org/log4j/2.x/manual/customloglevels.html)

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `ledger-db-config`:
  - `SPRING_DATASOURCE_URL`
    - URL of the `ledger-db` service
  - `SPRING_DATASOURCE_USERNAME`
    - username for the `ledger-db` database
  - `SPRING_DATASOURCE_PASSWORD`
    - password for the `ledger-db` database

### Kubernetes Resources

- [deployments/transactionhistory](/kubernetes-manifests/transaction-history.yaml)
- [service/transactionhistory](/kubernetes-manifests/transaction-history.yaml)

## Service README: ledger-db

### Ledger Database Service

The `ledger-db` service is an append-only ledger that acts as the source of truth
for all transaction data.

The container is a standard `postgres` image, with an added script to insert some
default transaction data on first launch.

Implemented using Postgres.

### Environment Variables

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank

- ConfigMap `demo-data-config`:
  - `USE_DEMO_DATA`
    - adds demo transaction data to the ledger when initialized if `True`
    - data is initialized with /src/ledger-db/initdb/1_create_transactions.sh

- ConfigMap `ledger-db-config`:
  - `POSTGRES_DB`
    - database name
  - `POSTGRES_USER`
    - database username
  - `POSTGRES_PASSWORD`
    - database password

### Kubernetes Resources

- [deployments/ledger-db](/kubernetes-manifests/ledger-db.yaml)
- [service/ledger-db](/kubernetes-manifests/ledger-db.yaml)

## Service README: user-service

### User Service

The user service manages user accounts and authentication. 
It creates and signs JWTs that are used by other services to authenticate users.

Implemented in Python with Flask.

### Endpoints

| Endpoint            | Type  | Auth? | Description                                                      |
| ------------------- | ----- | ----- | ---------------------------------------------------------------- |
| `/login`            | GET   |       |  Returns a JWT if authentication is successful.                  |
| `/ready`            | GET   |       |  Readiness probe endpoint.                                       |
| `/users`            | POST  |       |  Validates and creates a new user record.                        |
| `/version`          | GET   |       |  Returns the contents of `$VERSION`                              |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `PRIV_KEY_PATH`
  - the path to the private key for JWT signing, mounted as a secret
- `TOKEN_EXPIRY_SECONDS`
  - how long JWTs are valid before forcing user logout
- `LOG_LEVEL`
  - the service-specific [logging level](https://docs.python.org/3/library/logging.html#levels) (default: INFO)

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `accounts-db-config`:
  - `ACCOUNTS_DB_URI`
    - the complete URI for the `accounts-db` database

### Kubernetes Resources

- [deployments/userservice](/kubernetes-manifests/userservice.yaml)
- [service/userservice](/kubernetes-manifests/userservice.yaml)

## Service README: contacts

### Contacts Service

The contacts service stores a list of saved accounts associated with a user.
Data from the contacts service is used for drop down in "Send Payment" and "Deposit" forms.

Implemented in Python with Flask.

### Endpoints

| Endpoint                | Type  | Auth? | Description                                                        |
| ----------------------- | ----- | ----- | ------------------------------------------------------------------ |
| `/contacts/<username>`  | GET   | 🔒    |  Retrieve a list of saved accounts for the authenticated user.     |
| `/contacts/<username>`  | POST  | 🔒    |  Add a new saved account for the authenticated user.               |
| `/ready`                | GET   |       |  Readiness probe endpoint.                                         |
| `/version`              | GET   |       |  Returns the contents of `$VERSION`                                |

### Environment Variables

- `VERSION`
  - a version string for the service
- `PORT`
  - the port for the webserver
- `LOG_LEVEL`
  - the service-wide [logging level](https://docs.python.org/3/library/logging.html#levels) (default: INFO)

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank
  - `PUB_KEY_PATH`
    - the path to the JWT signer's public key, mounted as a secret

- ConfigMap `accounts-db-config`:
  - `ACCOUNTS_DB_URI`
    - the complete URI for the `accounts-db` database

### Kubernetes Resources

- [deployments/contacts](/kubernetes-manifests/contacts.yaml)
- [service/contacts](/kubernetes-manifests/contacts.yaml)

## Service README: accounts-db

### Accounts Database Service

The `accounts-db` service stores bank user account data.

The container base is a standard PostgreSQL image. On startup, it initializes
a database schema and loads test data using the scripts located in the `initdb/`
directory.

To access the default test user account, specify the appropriate environment
variables listed below. You may login to the account using the password
`password`.

### Environment Variables

- ConfigMap `environment-config`:
  - `LOCAL_ROUTING_NUM`
    - the routing number for our bank

- ConfigMap `demo-data-config`:
  - `USE_DEMO_DATA`
    - adds demo user accounts to the database when initialized if `True`
    - data is initialized with /src/accounts-db/initdb/1_load_testdata.sh

- ConfigMap `accounts-db-config`:
  - `POSTGRES_DB`
    - database name
  - `POSTGRES_USER`
    - database username
  - `POSTGRES_PASSWORD`
    - database password

### Kubernetes Resources

- [deployments/accounts-db](/kubernetes-manifests/accounts-db.yaml)
- [service/accounts-db](/kubernetes-manifests/accounts-db.yaml)

## Service README: loadgenerator

### Load Generator Service

The load generator continuously sends requests imitating users to the frontend service.
Pages are loaded, new accounts are periodically created, and transactions between accounts are created.

Implemented in Python with Locust.

### Load Generator Tasks

- view_login
  - load the `/login` page
- view_signup
  - load the `/signup` page
- signup
  - sends POST request to `/signup` to create a new user
- view_index
  - load the `/home` page
- view_home
  - load the / page
- payment
  - POST to `/payment`, sending money to other account
- deposit
  - POST to `/deposit`, depositing external money into account
- login
  - sends POST request to `/login` with stored credentials
- logout
  - sends a `/logout` POST request

### Environment Variables

- `FRONTEND_ADDR`
  - the address and port of the `frontend` service
- `USERS`
  - The number of concurrent users to simulate
- `LOG_LEVEL`
  - The [logging level](https://docs.python.org/3/library/logging.html#levels) (default: INFO)

### Kubernetes Resources

- [deployments/loadgenerator](/kubernetes-manifests/loadgenerator.yaml)
- [service/loadgenerator](/kubernetes-manifests/loadgenerator.yaml)
