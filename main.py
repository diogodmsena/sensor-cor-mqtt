#!/usr/bin/env python3
import time
import json
import subprocess
import socket
import paho.mqtt.client as mqtt

# --- Configurações MQTT ---
MQTT_BROKER = "200.137.1.176"
MQTT_PORT = 1883
MQTT_USER = "desafio02"
MQTT_PASSWORD = "desafio02.laica"
MQTT_BASE_TOPIC = "ha/desafio02"
DEVICE_NAME = "labrador_32b_02_diogo"

# --- Configurações do Sensor ---
GY33_I2C_ADDRESS = 0x29
TCS34725_COMMAND_BIT = 0x80
TCS34725_ENABLE = 0x00
TCS34725_ENABLE_PON = 0x01
TCS34725_ENABLE_AEN = 0x02
TCS34725_CDATAL = 0x14
TCS34725_RDATAL = 0x16
TCS34725_GDATAL = 0x18
TCS34725_BDATAL = 0x1A
TCS34725_ID = 0x12

# Barramento I2C usado no Labrador
I2C_BUS = "2"

# --- Funções Auxiliares ---
def connect_mqtt():
    """
    Tenta se conectar ao broker MQTT com as credenciais configuradas.
    Inicia o loop de rede em segundo plano (client.loop_start()).

    Retorna:
        mqtt.Client: O objeto do cliente conectado.
        None: Se a conexão falhar.
    """
    client = mqtt.Client()
    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, 60)
        client.loop_start()  # Inicia a thread de rede do MQTT
        print(f"Conectado ao broker MQTT: {MQTT_BROKER}:{MQTT_PORT}")
        return client
    except Exception as e:
        print(f"Erro ao conectar ao broker MQTT: {e}")
        return None

def on_connect(client, userdata, flags, rc):
    """
    Callback executado quando o cliente MQTT se conecta com sucesso ao broker.
    'rc' (return code) 0 significa sucesso.
    """
    if rc == 0:
        print("Conexão MQTT bem-sucedida!")
    else:
        print(f"Falha na conexão MQTT, código: {rc}")

def on_disconnect(client, userdata, rc):
    """
    Callback executado quando o cliente MQTT é desconectado.
    """
    print(f"Desconectado do broker MQTT com código: {rc}")

def get_ip_address():
    """
    Obtém o endereço IP local da máquina.

    Utiliza um truque de socket (conectando a um IP externo como o Google DNS)
    para descobrir qual interface de rede está sendo usada para a rota padrão.

    Retorna:
        str: O endereço IP local (ex: "192.168.1.10") ou "IP_NAO_ENCONTRADO".
    """
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
        s.close()
        return ip_address
    except Exception:
        return "IP_NAO_ENCONTRADO"

def get_ssid():
    """
    Obtém o nome da rede WiFi (SSID) à qual o dispositivo está conectado.

    Tenta dois métodos comuns em Linux:
    1. `nmcli`: Padrão para sistemas que usam NetworkManager.
    2. `iwgetid`: Uma ferramenta mais genérica para interfaces wireless.

    Retorna:
        str: O nome do SSID ou uma mensagem de erro/não encontrado.
    """
    try:
        # Primeiro tenta com nmcli (NetworkManager)
        result = subprocess.run(
            ["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
        for line in result.stdout.splitlines():
            if line.startswith("yes:"):
                return line.split(":")[1]

        # Tenta com iwgetid (interface direta)
        result = subprocess.run(
            ["iwgetid", "-r"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True
        )
        ssid = result.stdout.strip()
        if ssid:
            return ssid

        # Caso nada funcione
        return "SSID_NAO_ENCONTRADO"
    except Exception as e:
        return f"ERRO_SSID: {e}"

def i2c_address_exists(addr):
    """
    Verifica se um dispositivo I2C está presente no barramento e endereço especificados.
    Executa o comando 'i2cdetect' e procura pelo endereço na saída.

    Args:
        addr (int): O endereço I2C a ser verificado (ex: 0x29).

    Retorna:
        bool: True se o dispositivo for detectado, False caso contrário.
    """
    try:
        # Executa o comando i2cdetect no barramento especificado
        output = subprocess.check_output(["/usr/sbin/i2cdetect", "-y", I2C_BUS]).decode()
        # Verifica se o endereço (ex: '29') está presente na tabela de saída
        return hex(addr)[2:] in output
    except Exception as e:
        print(f"Erro ao executar i2cdetect: {e}")
        return False

def i2c_write_byte(addr, reg, value):
    """
    Escreve um único byte em um registrador de um dispositivo I2C.
    Abstrai o comando 'i2cset'.

    Args:
        addr (int): O endereço do dispositivo I2C.
        reg (int): O registrador no qual escrever.
        value (int): O valor (byte) a ser escrito.
    """
    try:
        subprocess.check_call(["i2cset", "-y", I2C_BUS, hex(addr), hex(reg), hex(value)])
    except Exception as e:
        print(f"Erro i2cset {reg}: {e}")

def i2c_read_word(addr, reg):
    """
    Lê uma 'palavra' (word, 2 bytes, little-endian) de um registrador de um dispositivo I2C.
    Abstrai o comando 'i2cget' com o modo 'w' (word).

    Args:
        addr (int): O endereço do dispositivo I2C.
        reg (int): O registrador do qual ler.

    Retorna:
        int: O valor lido (16 bits) ou None em caso de erro.
    """
    try:
        # 'w' no final indica que queremos ler uma "word" (2 bytes)
        output = subprocess.check_output(["i2cget", "-y", I2C_BUS, hex(addr), hex(reg), "w"])
        return int(output, 16)
    except Exception as e:
        print(f"Erro i2cget {reg}: {e}")
        return None

def read_sensor_data():
    """
    Executa a sequência completa de leitura do sensor de cor GY-33 (TCS34725).

    1. Verifica se o sensor está conectado no barramento I2C.
    2. Liga o oscilador do sensor (PON).
    3. Ativa o ADC do sensor (AEN) para iniciar a medição.
    4. Aguarda o tempo de integração (60ms).
    5. Lê os registradores de Clear, Red, Green e Blue.

    Retorna:
        dict: Um dicionário com as chaves {'r', 'g', 'b', 'clear'} ou None se a leitura falhar.
    """
    if not i2c_address_exists(GY33_I2C_ADDRESS):
        print(f"Sensor não detectado no I2C (0x{GY33_I2C_ADDRESS:02X}).")
        return None

    # Liga o sensor (Power ON)
    i2c_write_byte(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_ENABLE, TCS34725_ENABLE_PON)
    time.sleep(0.01) # Pequena pausa para estabilizar
    
    # Ativa a leitura do sensor (ADC Enable)
    i2c_write_byte(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_ENABLE, TCS34725_ENABLE_PON | TCS34725_ENABLE_AEN)
    time.sleep(0.060)  # Espera pelo tempo de integração do sensor (60ms)

    # Lê os dados (Clear, Red, Green, Blue)
    c = i2c_read_word(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_CDATAL)
    r = i2c_read_word(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_RDATAL)
    g = i2c_read_word(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_GDATAL)
    b = i2c_read_word(GY33_I2C_ADDRESS, TCS34725_COMMAND_BIT | TCS34725_BDATAL)

    # Verifica se todas as leituras foram bem-sucedidas
    if None in (c, r, g, b):
        return None
    return {"r": r, "g": g, "b": b, "clear": c}

def get_color_name(rgb_data):
    """
    Classifica os dados RGB brutos em um nome de cor predefinido ("Preto", "Vermelho", etc.).

    Utiliza o método da "distância euclidiana" no espaço de cores RGB.
    Ele calcula a "distância" entre a cor medida e um conjunto de cores de
    referência, e retorna o nome da cor de referência mais próxima.

    Trata "Preto" como um caso especial se a luminosidade (clear) for muito baixa.

    Args:
        rgb_data (dict): Dicionário contendo 'r', 'g', 'b', 'clear'.

    Retorna:
        str: O nome da cor mais próxima (ex: "Vermelho", "Preto", "Desconhecido").
    """
    r, g, b = rgb_data["r"], rgb_data["g"], rgb_data["b"]
    
    # Se a leitura de 'clear' (luminosidade total) for muito baixa, é preto.
    if rgb_data["clear"] < 100:
        return "Preto"

    # Valores de referência para cada cor (calibrados empiricamente)
    colors = {
        "Preto": (10, 10, 10),
        "Vermelho": (800, 50, 50),
        "Amarelo": (750, 750, 100),
        "Azul": (50, 50, 800),
        "Verde": (50, 800, 50)
    }

    min_distance = float("inf")
    closest_color = "Desconhecido"

    # Calcula a distância euclidiana 3D (R, G, B)
    for color_name, color_rgb in colors.items():
        c_r, c_g, c_b = color_rgb
        # Fórmula da distância: sqrt((r2-r1)^2 + (g2-g1)^2 + (b2-b1)^2)
        # Otimização: podemos comparar os quadrados das distâncias, evitando a raiz quadrada.
        distance = ((r - c_r)**2 + (g - c_g)**2 + (b - c_b)**2)**0.5
        
        if distance < min_distance:
            min_distance = distance
            closest_color = color_name

    return closest_color

def publish_data(client, rgb_data, ip_address, ssid):
    """
    Formata todos os dados coletados (sensor, rede) em um payload JSON
    e os publica no tópico MQTT apropriado.

    Args:
        client (mqtt.Client): O cliente MQTT conectado.
        rgb_data (dict): Os dados brutos do sensor ({'r', 'g', 'b', 'clear'}).
        ip_address (str): O IP local do dispositivo.
        ssid (str): O SSID da rede WiFi.
    """
    if not rgb_data:
        print("AVISO: Falha na leitura do sensor I2C. Nada a publicar.")
        return

    # Classifica a cor antes de enviar
    color_name = get_color_name(rgb_data)

    # Monta o payload JSON
    payload = {
        "team": "desafio02",
        "device": DEVICE_NAME,
        "ip": ip_address,
        "ssid": ssid,
        "sensor": "GY-33 (TCS34725)",
        "data": {
            "rgb": {"r": rgb_data["r"], "g": rgb_data["g"], "b": rgb_data["b"]},
            "clear": rgb_data["clear"],
            "cor": color_name  # Adiciona o nome da cor classificada
        },
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) # Formato ISO 8601 UTC
    }

    # Define o tópico de publicação
    topic = f"{MQTT_BASE_TOPIC}/{DEVICE_NAME.replace(' ', '_')}/color"
    
    # Publica o payload como uma string JSON
    client.publish(topic, json.dumps(payload))
    print(f"Publicado no tópico {topic}: {json.dumps(payload)}")

# --- Loop Principal ---
if __name__ == "__main__":

    # 1. Conecta ao MQTT
    mqtt_client = connect_mqtt()
    if not mqtt_client:
        print("Não foi possível conectar ao MQTT. Saindo.")
        exit(1) 

    # 2. Obtém informações de rede
    ip_address = get_ip_address()
    ssid = get_ssid()
    print(f"IP Local: {ip_address}, SSID: {ssid}")

    # 3. Inicia o loop infinito de leitura e publicação
    while True:
        # 3a. Lê os dados do sensor
        sensor_data = read_sensor_data()
        
        # 3b. Publica os dados
        if sensor_data:
            publish_data(mqtt_client, sensor_data, ip_address, ssid)
        else:
            # Mensagem de erro se o sensor falhar
            print("Sensor não disponível. Tentando novamente em 10s...")

        time.sleep(10)