from app.repositories import LocalAdapters

from .conftest import (
    LEARNER,
    OTHER_LEARNER,
    Q_HIDDEN,
    Q_MCQ,
    Q_WORD,
    TEACHER,
    install_local_adapter,
    make_token,
    make_wav,
)


def post(client, token, question_id=Q_MCQ, wav=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post(
        "/v1/transcriptions",
        headers=headers,
        data={"question_id": question_id},
        files={"audio": ("a.wav", wav if wav is not None else make_wav(1.0), "audio/wav")},
    )


def test_health_and_ready(client):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json() == {"ready": True, "model": "fake"}


def test_mcq_spoken_letter(client, fake):
    fake.queue.append("option bee")
    r = post(client, make_token(LEARNER))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["match"]["key"] == "B"
    assert body["readback"] == "B. Keyboard"
    assert body["match"]["spoken"] == "option B"
    assert body["needs_confirmation"] is True
    assert body["suggest_tap_fallback"] is False
    assert body["adapter"] is None
    assert "x-request-id" in r.headers


def test_mcq_unrecognised_suggests_tap(client, fake):
    fake.queue.append("hmm I am not sure")
    body = post(client, make_token(LEARNER)).json()
    assert body["match"]["key"] is None
    assert body["suggest_tap_fallback"] is True
    assert body["confidence"] <= 0.3


def test_mcq_prompt_includes_options(client, fake):
    post(client, make_token(LEARNER))
    assert "Keyboard" in fake.calls[-1]["prompt"] and "Printer" in fake.calls[-1]["prompt"]


def test_free_answer_has_no_match_and_topic_prompt(client, fake):
    fake.queue.append("keyboard")
    body = post(client, make_token(LEARNER), Q_WORD).json()
    assert body["match"] is None
    assert body["readback"] == "keyboard"
    assert body["suggest_tap_fallback"] is False
    assert fake.calls[-1]["prompt"].startswith("Computer words:")


def test_learner_gets_own_adapter_only(client, fake, settings):
    install_local_adapter(settings.adapter_dir, LEARNER, version=3)
    body = post(client, make_token(LEARNER)).json()
    assert body["adapter"] == {"id": "ad-3", "version": 3}
    assert fake.calls[-1]["adapter"].learner_id == LEARNER

    body = post(client, make_token(OTHER_LEARNER)).json()
    assert body["adapter"] is None


def test_teacher_preview_never_uses_learner_adapter(client, fake, settings):
    install_local_adapter(settings.adapter_dir, TEACHER, version=1)  # even if one existed
    body = post(client, make_token(TEACHER, role="teacher")).json()
    assert body["adapter"] is None


def test_requires_auth(client):
    r = post(client, None)
    assert r.status_code == 401 and r.json()["code"] == "unauthorized"


def test_expired_token(client):
    r = post(client, make_token(LEARNER, exp_in=-10))
    assert r.status_code == 401 and r.json()["code"] == "token_expired"


def test_wrong_signature_and_audience(client):
    assert post(client, make_token(LEARNER, secret="x" * 40)).status_code == 401
    assert post(client, make_token(LEARNER, aud="anon")).status_code == 401


def test_unassigned_question_is_404(client):
    r = post(client, make_token(LEARNER), Q_HIDDEN)
    assert r.status_code == 404 and r.json()["code"] == "question_not_found"


def test_bad_question_id_is_rejected(client):
    assert post(client, make_token(LEARNER), "not-a-uuid").status_code == 422


def test_silent_audio(client):
    r = post(client, make_token(LEARNER), wav=make_wav(1.0, amplitude=0.0))
    assert r.status_code == 422 and r.json()["code"] == "no_speech"


def test_oversized_upload(client, settings):
    r = post(client, make_token(LEARNER), wav=b"RIFF" + b"\0" * (settings.max_upload_bytes + 10))
    assert r.status_code == 413 and r.json()["code"] == "audio_too_large"


def test_rate_limit(client):
    token = make_token(LEARNER)
    codes = [post(client, token).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429


def test_admin_refresh_requires_token(client):
    assert client.post("/v1/admin/adapters/refresh").status_code == 403
    assert client.post("/v1/admin/adapters/refresh", headers={"Authorization": "Bearer nope"}).status_code == 403
    r = client.post("/v1/admin/adapters/refresh", headers={"Authorization": "Bearer admin-secret"})
    assert r.status_code == 204


async def test_local_adapters_missing_files(tmp_path):
    (tmp_path / LEARNER).mkdir()
    (tmp_path / LEARNER / "active.json").write_text('{"id": "x", "version": 9}')
    assert await LocalAdapters(tmp_path).active_for(LEARNER) is None
