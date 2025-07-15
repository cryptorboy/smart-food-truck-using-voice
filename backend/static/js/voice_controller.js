let recognition;
let listening = false;

function initVoice() {
  if (!('webkitSpeechRecognition' in window)) {
    alert("Voice recognition not supported.");
    return;
  }

  recognition = new webkitSpeechRecognition();
  recognition.lang = "en-IN";
  recognition.continuous = false;
  recognition.interimResults = false;

  recognition.onstart = () => {
    listening = true;
    document.getElementById("voice-status").innerText = "🎤 Listening...";
  };

  recognition.onerror = (event) => {
    console.error("Voice error:", event.error);
    alert("Voice recognition error: " + event.error);
  };

  recognition.onend = () => {
    listening = false;
    document.getElementById("voice-status").innerText = "";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    document.getElementById("voice-said").innerText = "You said: " + transcript;
    sendVoiceCommand(transcript);
  };
}

function startVoiceCommand() {
  if (!recognition) initVoice();
  recognition.start();
}

function sendVoiceCommand(text) {
  fetch("/core/api/voice-command/", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": getCSRFToken()
    },
    body: JSON.stringify({ command: text })
  })
    .then(response => response.json())
    .then(data => {
      console.log("Voice response:", data);
      if (data.reload) {
        window.location.reload();
      } else if (data.redirect_url) {
        window.location.href = data.redirect_url;
      } else if (data.message) {
        alert(data.message);
      }
    })
    .catch(err => {
      console.error("Voice command error:", err);
    });
}

function getCSRFToken() {
  return document.cookie
    .split("; ")
    .find(row => row.startsWith("csrftoken="))
    ?.split("=")[1];
}
