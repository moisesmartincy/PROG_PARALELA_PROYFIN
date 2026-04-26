from flask import Flask, render_template, request, jsonify
import requests
import json

app = Flask(__name__)

# URL del gateway (definida en docker-compose)
GATEWAY_URL = "http://gateway-service:5000"

# HTML template embebido para no necesitar archivos adicionales
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Chatbot Distribuido - Programación Paralela</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 800px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 10px;
        }
        
        .header p {
            opacity: 0.9;
            font-size: 1.1rem;
        }
        
        .chat-container {
            padding: 20px;
            height: 400px;
            overflow-y: auto;
            background: #f8fafc;
        }
        
        .message {
            margin: 10px 0;
            padding: 12px 18px;
            border-radius: 18px;
            max-width: 70%;
            animation: fadeIn 0.3s ease;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .user-message {
            background: #4f46e5;
            color: white;
            margin-left: auto;
            border-bottom-right-radius: 5px;
        }
        
        .bot-message {
            background: #e2e8f0;
            color: #1e293b;
            margin-right: auto;
            border-bottom-left-radius: 5px;
        }
        
        .input-container {
            padding: 20px;
            background: white;
            border-top: 1px solid #e2e8f0;
            display: flex;
            gap: 10px;
        }
        
        input[type="text"] {
            flex: 1;
            padding: 15px;
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            font-size: 1rem;
            transition: border-color 0.3s;
        }
        
        input[type="text"]:focus {
            outline: none;
            border-color: #4f46e5;
        }
        
        button {
            background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
            color: white;
            border: none;
            padding: 15px 30px;
            border-radius: 10px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.2s, box-shadow 0.2s;
        }
        
        button:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 20px rgba(79, 70, 229, 0.3);
        }
        
        .system-info {
            background: #f1f5f9;
            padding: 20px;
            border-top: 1px solid #e2e8f0;
            font-size: 0.9rem;
            color: #64748b;
        }
        
        .services-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 10px;
            margin-top: 10px;
        }
        
        .service-status {
            padding: 8px 12px;
            background: white;
            border-radius: 8px;
            text-align: center;
            font-weight: 500;
        }
        
        .service-healthy {
            color: #10b981;
            border: 2px solid #10b981;
        }
        
        .service-unhealthy {
            color: #ef4444;
            border: 2px solid #ef4444;
        }
        
        .typing-indicator {
            display: none;
            padding: 12px 18px;
            background: #e2e8f0;
            border-radius: 18px;
            width: fit-content;
            margin: 10px 0;
        }
        
        .typing-dots {
            display: inline-flex;
            gap: 4px;
        }
        
        .typing-dots span {
            width: 8px;
            height: 8px;
            background: #64748b;
            border-radius: 50%;
            animation: typing 1.4s infinite ease-in-out;
        }
        
        .typing-dots span:nth-child(1) { animation-delay: -0.32s; }
        .typing-dots span:nth-child(2) { animation-delay: -0.16s; }
        
        @keyframes typing {
            0%, 80%, 100% { transform: scale(0); }
            40% { transform: scale(1); }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🤖 Chatbot Distribuido</h1>
            <p>Demostración de Programación Paralela y Distribuida</p>
        </div>
        
        <div class="system-info">
            <strong>Sistema de Microservicios:</strong>
            <div class="services-grid" id="services-grid">
                <!-- Los estados de los servicios se cargarán aquí -->
            </div>
        </div>
        
        <div class="chat-container" id="chat-container">
            <div class="message bot-message">
                ¡Hola! Soy un chatbot distribuido. Mis componentes (NLU, respuesta y logging) 
                son microservicios independientes que se comunican entre sí. 
                Puedes preguntarme sobre el clima o saludarme.
            </div>
        </div>
        
        <div class="typing-indicator" id="typing-indicator">
            <div class="typing-dots">
                <span></span>
                <span></span>
                <span></span>
            </div>
        </div>
        
        <div class="input-container">
            <input type="text" id="message-input" 
                   placeholder="Escribe tu mensaje aquí..." 
                   onkeypress="handleKeyPress(event)">
            <button onclick="sendMessage()">Enviar</button>
        </div>
    </div>

    <script>
        let messageHistory = [];
        
        function updateServicesStatus() {
            fetch('/health')
                .then(response => response.json())
                .then(data => {
                    const grid = document.getElementById('services-grid');
                    grid.innerHTML = '';
                    
                    for (const [service, status] of Object.entries(data.services)) {
                        const div = document.createElement('div');
                        div.className = `service-status ${status.status === 'healthy' ? 
                            'service-healthy' : 'service-unhealthy'}`;
                        div.textContent = `${service}: ${status.status}`;
                        grid.appendChild(div);
                    }
                })
                .catch(() => {
                    const grid = document.getElementById('services-grid');
                    grid.innerHTML = '<div class="service-status service-unhealthy">Error cargando estados</div>';
                });
        }
        
        function addMessage(message, isUser = false) {
            const container = document.getElementById('chat-container');
            const messageDiv = document.createElement('div');
            messageDiv.className = `message ${isUser ? 'user-message' : 'bot-message'}`;
            messageDiv.textContent = message;
            container.appendChild(messageDiv);
            container.scrollTop = container.scrollHeight;
            
            if (isUser) {
                messageHistory.push({role: 'user', content: message});
            } else {
                messageHistory.push({role: 'bot', content: message});
            }
        }
        
        function showTypingIndicator(show) {
            document.getElementById('typing-indicator').style.display = 
                show ? 'block' : 'none';
        }
        
        function sendMessage() {
            const input = document.getElementById('message-input');
            const message = input.value.trim();
            
            if (!message) return;
            
            // Mostrar mensaje del usuario
            addMessage(message, true);
            input.value = '';
            
            // Mostrar indicador de typing
            showTypingIndicator(true);
            
            // Enviar al backend
            fetch('/chat', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({message: message})
            })
            .then(response => response.json())
            .then(data => {
                showTypingIndicator(false);
                if (data.response) {
                    addMessage(data.response);
                } else if (data.error) {
                    addMessage(`Error: ${data.error}`);
                }
            })
            .catch(error => {
                showTypingIndicator(false);
                addMessage('Error de conexión con el servidor');
                console.error('Error:', error);
            });
        }
        
        function handleKeyPress(event) {
            if (event.key === 'Enter') {
                sendMessage();
            }
        }
        
        // Actualizar estado de servicios cada 10 segundos
        updateServicesStatus();
        setInterval(updateServicesStatus, 10000);
        
        // Mensaje inicial del sistema
        addMessage('Sistema iniciado. Todos los servicios están operativos.', false);
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return HTML_TEMPLATE

@app.route('/chat', methods=['POST'])
def chat():
    try:
        response = requests.post(
            f"{GATEWAY_URL}/chat",
            json=request.json,
            timeout=10
        )
        return jsonify(response.json()), response.status_code
    except requests.exceptions.RequestException as e:
        return jsonify({
            'error': 'Gateway service unavailable',
            'details': str(e)
        }), 503

@app.route('/health', methods=['GET'])
def health():
    try:
        response = requests.get(f"{GATEWAY_URL}/health", timeout=5)
        return jsonify(response.json()), response.status_code
    except:
        return jsonify({
            'error': 'Cannot reach gateway service'
        }), 503

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)