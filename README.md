# Leitor de Sensor de Cor (GY-33) com Publicação MQTT

Este projeto consiste em um script Python projetado para rodar em um sistema Linux embarcado (Placa Caninos Loucos Labrador) que lê dados de um sensor de cor GY-33 (baseado no chip TCS34725) via I2C.

O script coleta os valores brutos de RGB e Clear, classifica-os em um nome de cor (ex: "Vermelho", "Verde"), obtém informações de rede (IP e SSID) e publica todos esses dados em um broker MQTT em formato JSON.

## 🚀 Funcionalidades

  * **Leitura de Sensor I2C:** Comunica-se com o sensor GY-33/TCS34725 para obter dados de cor.
  * **Verificação de Hardware:** Utiliza `i2cdetect` para garantir que o sensor está presente no barramento antes de tentar a leitura.
  * **Classificação de Cor:** Um algoritmo simples de distância euclidiana classifica os valores RGB brutos em nomes de cores predefinidos (Preto, Vermelho, Amarelo, Azul, Verde).
  * **Coleta de Dados de Rede:** Obtém automaticamente o endereço IP local e o nome da rede WiFi (SSID) do dispositivo.
  * **Publicação MQTT:** Conecta-se a um broker MQTT com autenticação e publica os dados formatados em JSON em um tópico específico.
  * **Resiliência:** O script é executado em um loop contínuo, publicando dados a cada 10 segundos e tratando falhas de leitura do sensor.

## 🛠 Hardware Requerido

  * Um dispositivo Linux embarcado (Ex: Toradex Labrador, Raspberry Pi, etc.).
  * Sensor de Cor GY-33 (TCS34725).
  * Conexão ao barramento I2C do dispositivo.

## ⚙️ Dependências e Pré-requisitos

### 1\. Bibliotecas Python

O script depende da biblioteca `paho-mqtt`. Você pode instalá-la usando `pip`:

```bash
pip install paho-mqtt
```

### 2\. Ferramentas de Sistema (Linux)

Este script chama ferramentas de linha de comando do sistema. Certifique-se de que elas estejam instaladas:

  * **`i2c-tools`**: Fornece os comandos `i2cdetect`, `i2cget` e `i2cset`.
    ```bash
    # Exemplo para sistemas baseados em Debian/Ubuntu
    sudo apt-get update
    sudo apt-get install i2c-tools
    ```
  * **`network-manager` ou `wireless-tools`**: Necessários para obter o SSID.
      * `nmcli` (parte do `network-manager`) é a primeira tentativa.
      * `iwgetid` (parte do `wireless-tools`) é a segunda tentativa.

### 3\. Permissões I2C

O usuário que executa o script precisa ter permissão para acessar o barramento I2C. A forma mais comum de fazer isso é adicionar o usuário ao grupo `i2c`:

```bash
sudo usermod -aG i2c $USER
```

**Atenção:** Você precisará **fazer logoff e login novamente** (ou reiniciar o dispositivo) para que essa alteração de grupo tenha efeito.

## 🔧 Configuração

Antes de executar, você **deve** editar as constantes na seção "Configurações" no topo do script:

```python
# --- Configurações MQTT ---
MQTT_BROKER = "127.0.0.1"   # Endereço do seu broker MQTT
MQTT_PORT = 1883            # Porta do broker
MQTT_USER = "user"          # Usuário de autenticação
MQTT_PASSWORD = "passwd"    # Senha de autenticação
MQTT_BASE_TOPIC = "topic"   # Tópico MQTT base
DEVICE_NAME = "device"      # Nome deste dispositivo

# --- Configurações do Sensor ---
GY33_I2C_ADDRESS = 0x29             # Endereço I2C do sensor (0x29 é o padrão)
I2C_BUS = "2"                       # Barramento I2C a ser usado (Ex: "1" para Raspberry Pi, "2" para Labrador)
```

## ▶️ Como Executar

1.  Garanta que todas as [Dependências e Pré-requisitos](https://www.google.com/search?q=%23-depend%C3%AAncias-e-pr%C3%A9-requisitos) estejam instalados e configurados.
2.  Configure as [variáveis de MQTT e I2C](https://www.google.com/search?q=%23-configura%C3%A7%C3%A3o) no script.
3.  Salve o arquivo (ex: `sensor_mqtt.py`).
4.  Torne o script executável:
    ```bash
    chmod +x sensor_mqtt.py
    ```
5.  Execute o script:
    ```bash
    ./sensor_mqtt.py
    ```
    Ou execute diretamente com o interpretador Python 3:
    ```bash
    python3 sensor_mqtt.py
    ```

O script começará a imprimir logs no console, indicando o status da conexão MQTT e os dados publicados.

## 📨 Exemplo de Payload MQTT

O script publicará no tópico `[MQTT_BASE_TOPIC]/[DEVICE_NAME]/color`.

**Tópico Exemplo:**
`ha/desafio02/labrador_32b/color`

**Payload JSON Exemplo:**

```json
{
  "team": "desafio02",
  "device": "labrador_32b",
  "ip": "192.168.1.10",
  "ssid": "MinhaRedeWiFi",
  "sensor": "GY-33 (TCS34725)",
  "data": {
    "rgb": {
      "r": 810,
      "g": 45,
      "b": 52
    },
    "clear": 1020,
    "cor": "Vermelho"
  },
  "timestamp": "2025-10-31T18:12:00"
}
```
