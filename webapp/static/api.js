// Shows the description of the API with Swagger UI, which is a copy in swagger/. Nothing comes from the internet.
"use strict";

const place = document.getElementById("api");

async function show() {
  const answer = await fetch("/api/v1/openapi.json");
  if (answer.status === 401) {
    const link = document.createElement("a");
    link.href = "/";
    link.textContent = "Sign in to the web app";
    const text = document.createElement("p");
    text.className = "message";
    text.append(link, " first. Then come back to this page.");
    place.replaceChildren(text);
    return;
  }
  const spec = await answer.json();
  SwaggerUIBundle({
    spec, domNode: place, deepLinking: true, docExpansion: "none", filter: true, displayRequestDuration: true,
    tryItOutEnabled: true, persistAuthorization: false, validatorUrl: null, defaultModelsExpandDepth: 0,
  });
}

show().catch(() => { place.textContent = "The web app doesn't answer. Is it still running?"; });
