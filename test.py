import requests
import json
import time

# URL base da API
BASE_URL = "http://localhost:5000"

def test_shorten_url():
    """Testa o encurtamento de URL"""
    print("\n=== Teste: Encurtar URL ===")
    
    data = {
        "url": "https://www.google.com",
        "custom_alias": "google-link",
        "expiration_days": 30,
        "max_clicks": 100
    }
    
    response = requests.post(f"{BASE_URL}/api/shorten", json=data)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    if response.status_code == 201:
        return response.json()['short_url'].split('/')[-1]
    return None

def test_redirect(short_code):
    print(f"\n=== Teste: Redirecionamento para {short_code} ===")
    
    try:
        response = requests.get(f"{BASE_URL}/{short_code}", allow_redirects=False)
        print(f"Status: {response.status_code}")
        if response.status_code == 302:
            print(f"Location: {response.headers.get('Location')}")
    except Exception as e:
        print(f"Erro: {e}")

def test_stats(short_code):
    """Testa as estatísticas"""
    print(f"\n=== Teste: Estatísticas para {short_code} ===")
    
    response = requests.get(f"{BASE_URL}/api/stats/{short_code}")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def test_list_urls():
    """Testa a listagem de URLs"""
    print("\n=== Teste: Listar URLs ===")
    
    response = requests.get(f"{BASE_URL}/api/list")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def test_duplicate_url():
    """Testa URL duplicada"""
    print("\n=== Teste: URL Duplicada ===")
    
    data = {
        "url": "https://www.google.com"
    }
    
    response = requests.post(f"{BASE_URL}/api/shorten", json=data)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def test_custom_alias_conflict():
    """Testa conflito de alias personalizado"""
    print("\n=== Teste: Conflito de Alias ===")
    
    data = {
        "url": "https://www.youtube.com",
        "custom_alias": "google-link"  # Alias já usado
    }
    
    response = requests.post(f"{BASE_URL}/api/shorten", json=data)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def test_invalid_url():
    """Testa URL inválida"""
    print("\n=== Teste: URL Inválida ===")
    
    data = {
        "url": "not-a-valid-url"
    }
    
    response = requests.post(f"{BASE_URL}/api/shorten", json=data)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def test_max_clicks():
    """Testa limite de cliques"""
    print("\n=== Teste: Limite de Cliques ===")
    
    # Criar URL com limite de 2 cliques
    data = {
        "url": "https://www.stackoverflow.com",
        "max_clicks": 2
    }
    
    response = requests.post(f"{BASE_URL}/api/shorten", json=data)
    if response.status_code == 201:
        short_code = response.json()['short_url'].split('/')[-1]
        print(f"URL criada: {short_code}")
        
        # Fazer 3 cliques para testar o limite
        for i in range(3):
            print(f"Clique {i+1}:")
            click_response = requests.get(f"{BASE_URL}/{short_code}", allow_redirects=False)
            print(f"  Status: {click_response.status_code}")
            if click_response.status_code != 302:
                print(f"  Response: {click_response.json()}")
            time.sleep(0.5)

def test_delete_url(short_code):
    """Testa a exclusão de URL"""
    print(f"\n=== Teste: Excluir URL {short_code} ===")
    
    response = requests.delete(f"{BASE_URL}/api/delete/{short_code}")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    
    # Tentar acessar a URL excluída
    print("Tentando acessar URL excluída:")
    access_response = requests.get(f"{BASE_URL}/{short_code}", allow_redirects=False)
    print(f"Status: {access_response.status_code}")
    if access_response.status_code != 302:
        print(f"Response: {access_response.json()}")

def test_health():
    """Testa o health check"""
    print("\n=== Teste: Health Check ===")
    
    response = requests.get(f"{BASE_URL}/api/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")

def main():
    """Executa todos os testes"""
    print("Iniciando testes do Sistema Encurtador de Links")
    
    try:
        # Teste de saúde da API
        test_health()
        
        # Teste básico de encurtamento
        short_code = test_shorten_url()
        
        if short_code:
            # Teste de redirecionamento
            test_redirect(short_code)
            
            # Teste de estatísticas
            test_stats(short_code)
        
        # Teste de URL duplicada
        test_duplicate_url()
        
        # Teste de conflito de alias
        test_custom_alias_conflict()
        
        # Teste de URL inválida
        test_invalid_url()
        
        # Teste de limite de cliques
        test_max_clicks()
        
        # Teste de listagem
        test_list_urls()
        
        # Teste de exclusão
        if short_code:
            test_delete_url(short_code)
        
        print("\n=== Testes Concluídos ===")
        
    except requests.exceptions.ConnectionError:
        print("Erro: Não foi possível conectar ao servidor.")
        print("Certifique-se de que o servidor Flask está rodando em http://localhost:5000")
    except Exception as e:
        print(f"Erro durante os testes: {e}")

if __name__ == "__main__":
    main()