import requests
import os

class WhatsAppGateway:
    def __init__(self, api_url=None, api_key=None, session="default"):
        # Credentials from user: WAHA_API_KEY=c2e2ed160bc14e8284d644cda3105534
        # WAHA_API_TEXT_URL="http://localhost:3000/api/sendText"
        self.api_url = api_url or os.getenv("WAHA_API_URL", "http://localhost:3000")
        self.api_key = api_key or os.getenv("WAHA_API_KEY", "c2e2ed160bc14e8284d644cda3105534")
        self.session = session

    def _get_headers(self):
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if self.api_key:
            headers["X-Api-Key"] = self.api_key
        return headers

    def _format_chat_id(self, phone):
        clean_phone = "".join(c for c in phone if c.isdigit())
        if not clean_phone.endswith("@c.us"):
            return f"{clean_phone}@c.us"
        return clean_phone

    def send_text(self, to_phone, message_text):
        """Envoie un message texte via l'API WAHA et retourne la réponse."""
        url = f"{self.api_url}/api/sendText"
        payload = {
            "chatId": self._format_chat_id(to_phone),
            "text": message_text,
            "session": self.session
        }
        
        try:
            print(f"Tentative d'envoi WhatsApp (Texte) à {to_phone}...", flush=True)
            response = requests.post(url, json=payload, headers=self._get_headers(), timeout=30)
            response.raise_for_status()
            print(f"Message envoyé avec succès à {to_phone}.", flush=True)
            return response.json()
        except Exception as e:
            error_msg = f"Erreur lors de l'envoi texte à {to_phone}: {str(e)}"
            print(error_msg, flush=True)
            return False

    def check_status(self):
        """Checks if the session is connected."""
        url = f"{self.api_url}/api/{self.session}/status"
        try:
            res = requests.get(url, headers={"Accept": "application/json", "X-Api-Key": self.api_key} if self.api_key else {"Accept": "application/json"})
            return res.json()
        except:
            return None
