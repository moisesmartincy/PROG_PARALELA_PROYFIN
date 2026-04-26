from flask import Flask, request, jsonify
import threading
import time
import redis
import json
from datetime import datetime

app = Flask(__name__)
redis_client = redis.Redis(host='redis', port=6379, db=0)
logs = []

class LogEntry:
    def __init__(self, message, service, level="INFO"):
        self.timestamp = datetime.now()
        self.message = message
        self.service = service
        self.level = level
    
    def to_dict(self):
        return {
            'timestamp': self.timestamp.isoformat(),
            'message': self.message,
            'service': self.service,
            'level': self.level
        }

def log_message(message, service="system", level="INFO"):
    entry = LogEntry(message, service, level)
    logs.append(entry)
    
    # Limitar tamaño de logs en memoria
    if len(logs) > 1000:
        logs.pop(0)
    
    # También guardar en Redis para persistencia
    redis_client.rpush('system_logs', json.dumps(entry.to_dict()))
    
    print(f"[{level}] {service}: {message}")

@app.route('/log', methods=['POST'])
def log_endpoint():
    data = request.json
    message = data.get('message', '')
    service = data.get('service', 'unknown')
    level = data.get('level', 'INFO')
    
    log_message(message, service, level)
    
    return jsonify({'status': 'logged'})

@app.route('/logs', methods=['GET'])
def get_logs():
    limit = request.args.get('limit', 50, type=int)
    recent_logs = [log.to_dict() for log in logs[-limit:]]
    return jsonify({'logs': recent_logs, 'count': len(recent_logs)})

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'logging-service'})

def listen_for_logs():
    # Escucha logs de todos los servicios a través de Redis
    pubsub = redis_client.pubsub()
    pubsub.psubscribe('*_logs')  # Suscribirse a todos los canales que terminen en _logs
    
    for message in pubsub.listen():
        if message['type'] == 'pmessage':
            try:
                data = json.loads(message['data'])
                log_message(
                    data.get('message', ''),
                    data.get('service', 'unknown'),
                    data.get('level', 'INFO')
                )
            except:
                pass

if __name__ == '__main__':
    # Iniciar listener en hilo separado
    listener_thread = threading.Thread(target=listen_for_logs)
    listener_thread.daemon = True
    listener_thread.start()
    
    log_message("Logging service iniciado", "logging-service")
    
    app.run(host='0.0.0.0', port=5003, debug=False)