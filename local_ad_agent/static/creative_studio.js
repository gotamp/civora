async function postJson(path, payload) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const body = await res.json();
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`);
  return body;
}

function parseCsv(value) {
  return value
    .split(",")
    .map((v) => v.trim())
    .filter(Boolean);
}

(function boot() {
  const form = document.getElementById("creative-form");
  const campaignForm = document.getElementById("campaign-form");
  const saveBtn = document.getElementById("generate-save-btn");
  const feedback = document.getElementById("creative-feedback");
  const output = document.getElementById("creative-json");

  const now = new Date();
  const plus24 = new Date(now.getTime() + 24 * 60 * 60 * 1000);
  campaignForm.elements.start_at.value = now.toISOString();
  campaignForm.elements.end_at.value = plus24.toISOString();

  function collectCreativePayload() {
    return {
      brand: form.elements.brand.value.trim(),
      product: form.elements.product.value.trim(),
      audience: form.elements.audience.value.trim(),
      objective: form.elements.objective.value.trim(),
      tone: form.elements.tone.value.trim(),
      placement: form.elements.placement.value.trim(),
      constraints: form.elements.constraints.value.trim(),
    };
  }

  function collectCampaignPayload(creative) {
    const headline = Array.isArray(creative.headline_options) && creative.headline_options.length
      ? creative.headline_options[0]
      : `${form.elements.brand.value.trim()} ${form.elements.product.value.trim()}`;
    return {
      name: headline,
      media_url: campaignForm.elements.media_url.value.trim(),
      duration_sec: Number(campaignForm.elements.duration_sec.value),
      start_at: campaignForm.elements.start_at.value.trim(),
      end_at: campaignForm.elements.end_at.value.trim(),
      target_tags: parseCsv(campaignForm.elements.target_tags.value),
    };
  }

  async function generateCreative() {
    const result = await postJson("/creative/generate", collectCreativePayload());
    output.textContent = JSON.stringify(result.creative, null, 2);
    return result;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    feedback.textContent = "Generating...";
    try {
      const result = await generateCreative();
      feedback.textContent =
        result.mode === "openai"
          ? "Generated with OpenAI"
          : `Generated with fallback (${result.warning || "offline mode"})`;
    } catch (err) {
      feedback.textContent = `Error: ${err.message}`;
    }
  });

  saveBtn.addEventListener("click", async () => {
    feedback.textContent = "Generating and saving ad...";
    try {
      const result = await generateCreative();
      const adPayload = collectCampaignPayload(result.creative);
      await postJson("/ads", adPayload);
      feedback.textContent =
        result.mode === "openai"
          ? "Generated with OpenAI and saved as campaign ad"
          : `Generated with fallback and saved (${result.warning || "offline mode"})`;
    } catch (err) {
      feedback.textContent = `Error: ${err.message}`;
    }
  });
})();
