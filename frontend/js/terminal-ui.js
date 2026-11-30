function renderWebTerminal(root) {
  root.innerHTML = `
    <div class="live-terminal">
      <div class="live-terminal-bar">
        <span>● LEXSUS TERMINAL</span>
        <span id="terminalStatus">CONNECTING...</span>
        <button id="terminalClear">CLEAR</button>
        <button id="terminalReconnect">RECONNECT</button>
      </div>
      <div id="liveTerminalScreen"></div>
      <div class="live-terminal-footer">
        LEXSUS SERVER 2.0 · BASH · STUDENT USER
      </div>
    </div>`;

  const screen = document.getElementById("liveTerminalScreen");
  const status = document.getElementById("terminalStatus");
  const term = new Terminal({
    cursorBlink: true,
    fontSize: 14,
    fontFamily: "monospace",
    scrollback: 5000,
    theme: {
      background: "#080b12",
      foreground: "#d7e2f0",
      cursor: "#a3e635",
      green: "#a3e635",
      cyan: "#38bdf8",
      red: "#fb7185"
    }
  });

  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit);
  term.open(screen);
  fit.fit();

  let socket = null;
  let closed = false;

  function connect() {
    closed = false;
    if (socket) socket.close();

    status.textContent = "CONNECTING...";
    term.write("\r\n\x1b[36mConnecting to LEXSUS shell...\x1b[0m\r\n");

    const protocol = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(
      protocol + "//" + location.host + "/api/v1/terminal/ws"
    );

    socket.onopen = () => {
      status.textContent = "CONNECTED";
      status.style.color = "#a3e635";
      fit.fit();
      socket.send(JSON.stringify({
        type: "resize", cols: term.cols, rows: term.rows
      }));
      term.focus();
    };

    socket.onmessage = event => term.write(event.data);

    socket.onerror = () => {
      status.textContent = "CONNECTION ERROR";
    };

    socket.onclose = event => {
      status.textContent = "DISCONNECTED";
      if (closed) return;
      if (event.code === 1008) {
        showLogin();
      } else {
        term.write("\r\n\x1b[31mConnection closed.\x1b[0m\r\n");
      }
    };
  }

  function showLogin() {
    const panel = document.createElement("div");
    panel.className = "terminal-login";
    panel.innerHTML = `
      <h3>Administrator login</h3>
      <form id="terminalLoginForm">
        <input name="username" placeholder="Username" required>
        <input name="password" type="password"
          placeholder="Password" required>
        <button type="submit">LOGIN</button>
      </form>
      <p id="terminalLoginError"></p>`;
    root.appendChild(panel);

    panel.querySelector("form").onsubmit = async event => {
      event.preventDefault();
      const form = new FormData(event.currentTarget);
      const error = panel.querySelector("#terminalLoginError");
      try {
        await accessRequest("/auth/login", {
          method: "POST",
          body: JSON.stringify({
            username: form.get("username"),
            password: form.get("password")
          })
        });
        panel.remove();
        term.clear();
        connect();
      } catch (e) {
        error.textContent = e.message;
      }
    };
  }

  term.onData(data => {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({type: "input", data}));
    }
  });

  document.getElementById("terminalClear").onclick = () => term.clear();
  document.getElementById("terminalReconnect").onclick = connect;

  window.addEventListener("resize", () => {
    try {
      fit.fit();
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({
          type: "resize", cols: term.cols, rows: term.rows
        }));
      }
    } catch (_) {}
  });

  connect();
}
