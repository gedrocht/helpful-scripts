// Shows the description of the API. SPEC comes from api-spec.js, which the build writes.
"use strict";

SwaggerUIBundle({
  spec: SPEC, domNode: document.getElementById("api"), deepLinking: true, docExpansion: "none", filter: true,
  supportedSubmitMethods: [], validatorUrl: null, defaultModelsExpandDepth: 0,
});
