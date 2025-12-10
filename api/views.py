import json
import os
from openai import OpenAI
from deepgram import Deepgram
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt

def get_openai_client():
    """Получить клиент OpenAI, инициализированный с API ключом"""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is not set")
    return OpenAI(api_key=api_key)

def get_deepgram_client():
    """Получить клиент Deepgram, инициализированный с API ключом"""
    api_key = os.environ.get("DEEPGRAM_API_KEY")
    if not api_key:
        raise ValueError("DEEPGRAM_API_KEY environment variable is not set")
    return Deepgram(api_key)
@csrf_exempt
async def transcribe(request):
    if request.method == "POST":
        form = request.POST
        files = request.FILES

        url = form.get("url")
        features = form.get("features")
        model = form.get("model")
        version = form.get("version")
        tier = form.get("tier")

        dgFeatures = json.loads(features)
        dgRequest = None

        try:
            if url and url.startswith("https://res.cloudinary.com/deepgram"):
                dgRequest = {"url": url}

            if "file" in files:
                file = files["file"]
                dgRequest = {"mimetype": file.content_type, "buffer": file.read()}

            dgFeatures["model"] = model

            if version:
                dgFeatures["version"] = version

            if model == "whisper":
                dgFeatures["tier"] = tier

            if not dgRequest:
                raise Exception(
                    "Error: You need to choose a file to transcribe your own audio."
                )

            deepgram = get_deepgram_client()
            transcription = await deepgram.transcription.prerecorded(
                dgRequest, dgFeatures
            )

            text = transcription["results"]["channels"][0]["alternatives"][0]["transcript"]

            # If text too short → no summary
            if len(text) < 100:
                return JsonResponse({
                    "model": model,
                    "version": version,
                    "tier": tier,
                    "text": text,
                    "summary": None,
                })

            # If >300 chars → Summarize using ChatGPT
            openai = get_openai_client()
            chat_response = openai.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "user", "content": f"Summarize this text into structured bullet points:\n\n{text}"}
                ],
                temperature=0.2
            )

            summary = chat_response.choices[0].message.content

            return JsonResponse({
                "model": model,
                "version": version,
                "tier": tier,
                "text": text,
                "summary": summary,
            })

        except Exception as error:
            return json_abort(str(error))

    return HttpResponseBadRequest("Invalid HTTP method")


def json_abort(message):
    return HttpResponseBadRequest(json.dumps({"err": str(message)}))


