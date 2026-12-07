// Interface do AgendaFácil. As regras de negócio ficam na API: a tela só envia e mostra.
"use strict";

const $ = (id) => document.getElementById(id);

const state = { serviceId: null, key: null, keyFor: "", slotsRequest: 0, listRequest: 0 };

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// Toda chamada passa por aqui. "show" copia o pedido e a resposta para o painel de baixo.
async function api(method, url, { body, headers = {}, show = false } = {}) {
  let status = 0;
  let data;
  try {
    const response = await fetch(url, {
      method,
      headers: body ? { "Content-Type": "application/json", ...headers } : headers,
      body: body ? JSON.stringify(body) : undefined,
    });
    status = response.status;
    data = await response.json();
  } catch {
    data = { error: { code: "NO_RESPONSE", message: "Não foi possível falar com a API." } };
  }
  const ok = status >= 200 && status < 300;
  if (show) {
    $("request").textContent = `${method} ${url} → ${status || "sem resposta"}`;
    $("request").className = ok ? "requisicao sucesso" : "requisicao erro";
    $("response").textContent = JSON.stringify(data, null, 2);
  }
  return { ok, status, data };
}

function say(text, ok) {
  $("message").textContent = text;
  $("message").className = ok ? "aviso sucesso" : "aviso erro";
  $("message").hidden = false;
}

const errorText = (data) =>
  data.error ? `${data.error.message} (${data.error.code})` : "Erro inesperado.";

const money = (value) => value.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

// "2026-12-08T10:00:00" -> "08/12/2026" e "10:00"
const day = (iso) => iso.slice(0, 10).split("-").reverse().join("/");
const hour = (iso) => iso.slice(11, 16);

function nextWorkingDay() {
  const date = new Date();
  do {
    date.setDate(date.getDate() + 1);
  } while (date.getDay() === 0);
  const pad = (number) => String(number).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

async function loadServices() {
  const { ok, data } = await api("GET", "/services", { show: true });
  if (!ok) return say(errorText(data), false);
  state.serviceId = data[0]?.id ?? null;
  $("services").replaceChildren(
    ...data.map((service) => {
      const button = element("button", undefined, "servico");
      button.type = "button";
      button.setAttribute("role", "radio");
      button.setAttribute("aria-checked", String(service.id === state.serviceId));
      button.append(
        element("strong", service.name),
        element("span", service.description),
        element("span", `${money(service.price)} · ${service.duration_minutes} min`, "preco"),
      );
      button.addEventListener("click", () => {
        state.serviceId = service.id;
        for (const other of $("services").children) {
          other.setAttribute("aria-checked", String(other === button));
        }
        loadSlots(true);
      });
      return button;
    }),
  );
  await loadSlots(false);
}

async function loadSlots(show) {
  const request = ++state.slotsRequest;
  const date = $("date").value;
  if (!state.serviceId || !date) {
    $("slots").replaceChildren(element("p", "Escolha o serviço e a data.", "nota"));
    return;
  }
  const query = new URLSearchParams({ service_id: state.serviceId, date });
  const { ok, data } = await api("GET", `/appointments/availability?${query}`, { show });
  if (request !== state.slotsRequest) return; // chegou uma resposta antiga
  if (!ok) {
    $("slots").replaceChildren(element("p", errorText(data), "nota"));
    return;
  }
  if (data.available_times.length === 0) {
    $("slots").replaceChildren(element("p", "Nenhum horário livre neste dia.", "nota"));
    return;
  }
  $("slots").replaceChildren(
    ...data.available_times.map((time) => {
      const button = element("button", time, "horario");
      button.type = "button";
      button.addEventListener("click", () => {
        $("time").value = time;
        markSelectedSlot();
      });
      return button;
    }),
  );
  markSelectedSlot();
}

function markSelectedSlot() {
  for (const button of $("slots").querySelectorAll("button")) {
    button.setAttribute("aria-pressed", String(button.textContent === $("time").value));
  }
}

async function loadAppointments(show) {
  const request = ++state.listRequest;
  const query = new URLSearchParams();
  if ($("filter-date").value) query.set("date", $("filter-date").value);
  if ($("filter-status").value) query.set("status", $("filter-status").value);
  const url = query.size ? `/appointments?${query}` : "/appointments";
  const { ok, data } = await api("GET", url, { show });
  if (request !== state.listRequest) return;
  if (!ok) {
    $("appointments").replaceChildren();
    $("list-note").textContent = errorText(data);
    return;
  }
  let note = data.length === 0 ? "Nenhum agendamento." : `${data.length} agendamento(s).`;
  if (data.length === 100) note = "Mostrando os 100 primeiros. Filtre por data para ver outros.";
  $("list-note").textContent = note;
  $("appointments").replaceChildren(...data.map(appointmentItem));
}

function appointmentItem(appointment) {
  const cancelled = appointment.status === "CANCELLED";
  const item = element("li", undefined, cancelled ? "cancelado" : "");
  const info = element("div");
  info.append(
    element(
      "strong",
      `${day(appointment.starts_at)} · ${hour(appointment.starts_at)} às ${hour(appointment.ends_at)}`,
    ),
    element("span", `#${appointment.id} · ${appointment.service_name}`),
    element("span", `${appointment.client_name} · ${appointment.client_phone}`),
  );
  item.append(info);

  if (cancelled) {
    item.append(element("span", "Cancelado", "etiqueta"));
    return item;
  }
  // Dois cliques para cancelar: o primeiro só pede confirmação
  const button = element("button", "Cancelar", "secundario");
  button.type = "button";
  button.addEventListener("click", async () => {
    if (button.dataset.confirm !== "yes") {
      button.dataset.confirm = "yes";
      button.textContent = "Confirmar cancelamento";
      return;
    }
    button.disabled = true;
    const url = `/appointments/${appointment.id}/cancel`;
    const { ok, data } = await api("PATCH", url, { show: true });
    say(ok ? `Agendamento #${appointment.id} cancelado.` : errorText(data), ok);
    await Promise.all([loadAppointments(false), loadSlots(false)]);
  });
  item.append(button);
  return item;
}

async function book(event) {
  event.preventDefault();
  const payload = {
    client_name: $("name").value,
    client_phone: $("phone").value,
    service_id: state.serviceId,
    date: $("date").value,
    time: $("time").value,
  };

  // RN14: se a resposta se perder, repetir o mesmo pedido usa a mesma chave
  const signature = JSON.stringify(payload);
  if (state.keyFor !== signature) {
    state.key = `web-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
    state.keyFor = signature;
  }

  $("submit").disabled = true;
  const { ok, status, data } = await api("POST", "/appointments", {
    body: payload,
    headers: { "Idempotency-Key": state.key },
    show: true,
  });
  $("submit").disabled = false;

  if (status > 0 && status < 500) state.keyFor = ""; // houve resposta definitiva
  if (ok) {
    say(`Agendado: ${data.service_name}, ${day(data.starts_at)} às ${hour(data.starts_at)}.`, true);
    $("time").value = "";
  } else {
    say(errorText(data), false);
  }
  await Promise.all([loadAppointments(false), loadSlots(false)]);
}

$("date").value = nextWorkingDay();
$("date").addEventListener("change", () => loadSlots(true));
$("time").addEventListener("input", markSelectedSlot);
$("booking").addEventListener("submit", book);
$("filter-date").addEventListener("change", () => loadAppointments(true));
$("filter-status").addEventListener("change", () => loadAppointments(true));
$("clear-filters").addEventListener("click", () => {
  $("filter-date").value = "";
  $("filter-status").value = "";
  loadAppointments(true);
});

loadServices();
loadAppointments(false);
