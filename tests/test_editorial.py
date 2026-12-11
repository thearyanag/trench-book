from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from decimal import localcontext
import io
import json
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from baglore.editorial import (COPY, MODEL, ENDPOINT, Decider, Editor, EditorialError, assemble,
                               candidate_state, copy_options, fingerprint, questions_for, validate_response,
                               deck_review_request, deck_options, fact_ids, strong_social)
from baglore.fomo_wrap import build_fomo_wrap
from baglore.social import atomic_json
from baglore.ui import ROOT, get_wrap


def frank():
    source = json.loads((ROOT / "outputs/social/fomo/frankdegods.json").read_text())
    return build_fomo_wrap(source, include_candidates=True)


def reply_for(model):
    return reply_for_questions(questions_for(model))


def reply_for_questions(questions):
    answers = {}
    for name, question in questions.items():
        if question["type"] == "noul":
            answer = {"type": "noul", "noul": .98}
        elif question["type"] == "score":
            answer = {"type": "score", "score": 3, "confidence": 1,
                      "probabilities": {str(i): 1 if i == 3 else 0 for i in range(5)}}
        else:
            options = list(question["criteria"])
            choice = options[-1]
            answer = {"type": "choice", "choice": choice, "confidence": 1,
                      "probabilities": {key: int(key == choice) for key in options}}
        answers[name] = answer
    return {"model": MODEL, "answers": answers, "usage": {"input_tokens": 10000, "output_tokens": len(answers)}}


class FakeDecider:
    def __init__(self): self.requests = 0
    def evaluate(self, model):
        self.requests += 1
        answers, usage = validate_response(reply_for(model), questions_for(model))
        return {"answers": answers, "usage": usage}
    def review_decks(self, options):
        self.requests += 1
        self.review_state, questions = deck_review_request(options)
        reply = reply_for_questions(questions)
        reply["usage"]["input_tokens"] = 1000
        answers, usage = validate_response(reply, questions)
        return {"answers": answers, "usage": usage}


class Response:
    def __init__(self, data): self.data = json.dumps(data).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self, limit): return self.data[:limit]


class EditorialTests(unittest.TestCase):
    def test_deck_review_can_verify_cover_totals_and_ranked_position_results(self):
        model = frank()
        state, _ = deck_review_request({'social_first':model})
        self.assertEqual(state['stats'], model['stats'])
        self.assertEqual(state['period'], model['period'])
        rows = {c['id']:c for c in state['completeDecks']['social_first']}
        ranked = next(c for c in model['cards'] if c['id'] in rows and c.get('positions'))
        self.assertEqual(rows[ranked['id']]['positions'][0]['reportedPnl'], ranked['positions'][0]['reportedPnl'])
        self.assertNotIn('"wallet":', json.dumps(state))

    def test_compact_deck_can_omit_cultural_captions_without_losing_social_moments(self):
        model = frank()
        fake = FakeDecider()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            editor.curate(model, client=fake)
            decisions = json.loads(editor.path(model).read_text())['decisions']
        options = deck_options(model, decisions)
        compact_ids = options['compact']['defaultSelection']
        self.assertFalse(any(c['kind'] == 'special-edition' for c in model['cards'] if c['id'] in compact_ids))
        protected = {c['id'] for c in options['social_first']['cards']
                     if c['id'] in options['social_first']['defaultSelection'] and strong_social(c)}
        self.assertTrue(protected <= set(compact_ids))

    def test_old_deck_review_is_not_reused_for_a_changed_evidence_contract(self):
        model = frank()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            editor.curate(model, client=FakeDecider())
            plan = json.loads(editor.path(model).read_text())
            del plan['deckReviewPolicy']
            atomic_json(editor.path(model), plan)
            self.assertEqual(editor.cached(model)['editorial']['status'], 'invalid-cache')
            # Candidate judgments remain reusable; only the deck is reviewed again.
            fake = FakeDecider()
            result = editor.curate(model, client=fake)
            self.assertEqual(result['editorial']['status'], 'curated')
            self.assertEqual(fake.requests, 1)

    def test_broader_pool_keeps_real_figures_and_the_existing_fallback_deck(self):
        model = frank()
        self.assertGreater(len(model["cards"]), 10)
        self.assertEqual(len(model["defaultSelection"]), 10)
        repeats = [c for c in model["cards"] if c["kind"] == "fomo-repeat"]
        self.assertGreater(len(repeats), 1)
        self.assertEqual(max(c["values"]["count"] for c in repeats), 37)

    def test_selection_preserves_evidence_values_and_both_outcome_signs(self):
        model = frank()
        before = deepcopy(model)
        with tempfile.TemporaryDirectory() as root:
            result = Editor(root).curate(model, client=FakeDecider())
        self.assertEqual(model, before)
        self.assertEqual(result["defaultSelection"][0], "cover")
        self.assertEqual(result["defaultSelection"][-1], "summary")
        self.assertLessEqual(len(result["defaultSelection"]), 10)
        old = {c["id"]: c for c in before["cards"]}
        for c in result["cards"]:
            if c["id"] != "summary":
                self.assertEqual(c["values"], old[c["id"]]["values"])
            self.assertEqual(c.get("token"), old[c["id"]].get("token"))
            if c["id"] != "summary":
                self.assertEqual(c["receipts"], old[c["id"]]["receipts"])
        selected = [c for c in result["cards"] if c["id"] in result["defaultSelection"]]
        self.assertTrue(any(c.get("outcome") == "loss" or c["values"].get("reportedPnl", "0").startswith("-") for c in selected))
        self.assertTrue(any(c["kind"] in ("fomo-thesis", "fomo-audience") for c in selected))
        self.assertLessEqual(sum(c["kind"] == "fomo-repeat" for c in selected), 1)
        for negative in (True, False):
            positions = [c for c in selected if c["kind"] == "fomo-position"]
            self.assertLessEqual(sum(c["values"]["reportedPnl"].startswith("-") == negative for c in positions), 1)

    def test_uncertain_copy_keeps_original_and_unsupported_framing_is_omitted(self):
        model = frank()
        fake = FakeDecider()
        def evaluate(m):
            value = FakeDecider.evaluate(fake, m)
            for key in value["answers"]:
                if key.endswith("_copy"): value["answers"][key]["confidence"] = .2
            idx = next(i for i,c in enumerate(m["cards"]) if c["id"] == "fomo-returning")
            value["answers"][f"c{idx}_fit"]["noul"] = .4
            return value
        fake.evaluate = evaluate
        with tempfile.TemporaryDirectory() as root:
            result = Editor(root).curate(model, client=fake)
        self.assertNotIn("fomo-returning", result["defaultSelection"])
        self.assertFalse(any(c.get("editorialHeadline") for c in result["cards"]))

    def test_cache_replays_without_a_model_and_changes_in_facts_invalidate_it(self):
        model, client = frank(), FakeDecider()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            first = editor.curate(model, client=client)
            second = editor.curate(model, client=client)
            self.assertEqual(client.requests, 2)
            self.assertTrue(second["editorial"]["cacheHit"])
            self.assertEqual(first["defaultSelection"], second["defaultSelection"])
            self.assertEqual(first["editorial"]["estimatedCostUsd"], "0.00022")
            changed = deepcopy(model)
            changed["cards"][0]["values"]["positions"] += 1
            self.assertEqual(editor.cached(changed)["editorial"]["status"], "not-curated")
            self.assertEqual(editor.path(model).stat().st_mode & 0o777, 0o600)

    def test_failed_refresh_cannot_replace_a_valid_editorial_plan(self):
        model = frank()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            editor.curate(model, client=FakeDecider())
            before = editor.path(model).read_bytes()
            completed_before = editor.completed_path(model["id"]).read_bytes()
            client = FakeDecider()
            client.evaluate = lambda m: (_ for _ in ()).throw(EditorialError("invalid-response", "fixture"))
            with self.assertRaises(EditorialError): editor.curate(model, refresh=True, client=client)
            self.assertEqual(editor.path(model).read_bytes(), before)
            self.assertEqual(editor.completed_path(model["id"]).read_bytes(), completed_before)

    def test_reader_keeps_completed_selection_when_rendered_copy_invalidates_candidate_cache(self):
        model = frank()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            final = editor.curate(model, client=FakeDecider())
            # The final result is authoritative for reads, even if building a new
            # candidate fingerprint would no longer find the paid decision.
            with patch("baglore.ui.ROOT", Path(root)), patch.object(Editor, "cached", side_effect=AssertionError("Candidate fallback")):
                result = get_wrap(model["id"])
            self.assertEqual(result["defaultSelection"], final["defaultSelection"])
            recap = next(c for c in result["cards"] if c["id"] == "summary")
            expected = next(c for c in final["cards"] if c["id"] == "summary")
            self.assertEqual(recap["values"]["selectedStoryIds"], expected["values"]["selectedStoryIds"])
            self.assertEqual(recap["receipts"], expected["receipts"])
            self.assertEqual(result["editorial"]["status"], "curated")
            self.assertEqual(result["editorial"]["requests"], 0)

    def test_invalid_completed_deck_cannot_fall_back_to_a_larger_candidate_deck(self):
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            final = editor.curate(frank(), client=FakeDecider())
            final["defaultSelection"].remove("summary")
            with self.assertRaises(EditorialError): editor.save_completed(final)
            final["id"] = "another-user"
            atomic_json(editor.completed_path("frankdegods"), final)
            with patch("baglore.ui.ROOT", Path(root)):
                with self.assertRaises(EditorialError): get_wrap("frankdegods")

    def test_unknown_copy_or_candidate_id_in_cache_is_rejected(self):
        model = frank()
        with tempfile.TemporaryDirectory() as root:
            editor = Editor(root)
            editor.curate(model, client=FakeDecider())
            plan = json.loads(editor.path(model).read_text())
            plan["decisions"][0]["copy"] = "invented-text"
            atomic_json(editor.path(model), plan)
            self.assertEqual(editor.cached(model)["editorial"]["status"], "invalid-cache")
            plan["decisions"][0]["id"] = "invented-trade"
            with self.assertRaises(EditorialError): assemble(model, plan["decisions"])

    def test_wallet_cards_with_no_token_work_and_do_not_send_artwork_or_wallet_addresses(self):
        model = get_wrap("aryan", editorial=False)
        state = candidate_state(model)
        self.assertNotIn("sourceWallet", json.dumps(state))
        self.assertNotIn("logoUrl", json.dumps(state))
        with tempfile.TemporaryDirectory() as root:
            result = Editor(root).curate(model, client=FakeDecider())
        self.assertIn("summary", result["defaultSelection"])

    def test_reading_the_ui_model_never_calls_a_paid_endpoint(self):
        model = get_wrap("frankdegods", editorial=False)
        with tempfile.TemporaryDirectory() as root:
            Editor(root).curate(model, client=FakeDecider())
            with patch("baglore.ui.ROOT", Path(root)), patch.object(Decider, "evaluate", side_effect=AssertionError("Paid GET")):
                for _ in range(2):
                    result = get_wrap("frankdegods")
                    self.assertEqual(result["editorial"]["status"], "curated")
                    self.assertTrue(result["editorial"]["cacheHit"])

    def test_cached_ingestion_replay_does_not_change_the_editorial_fingerprint(self):
        source = json.loads((ROOT / "outputs/social/fomo/frankdegods.json").read_text())
        replay = deepcopy(source)
        replay["completedAt"] = "2026-12-07T00:00:00Z"
        self.assertEqual(fingerprint(build_fomo_wrap(source, include_candidates=True)),
                         fingerprint(build_fomo_wrap(replay, include_candidates=True)))

    def test_background_worker_and_cli_share_the_same_fingerprint_at_different_precision(self):
        source = json.loads((ROOT / "outputs/social/fomo/frankdegods.json").read_text())
        def calculate(precision):
            with localcontext() as context:
                context.prec = precision
                return fingerprint(build_fomo_wrap(source, include_candidates=True))
        with ThreadPoolExecutor(max_workers=1) as worker:
            self.assertEqual(calculate(50), worker.submit(calculate, 28).result())

    def test_original_headlines_and_body_are_read_from_the_real_renderer(self):
        state = candidate_state(frank())
        rows = {c["id"]:c for c in state["candidates"]}
        repeat = rows["fomo-returning"]
        self.assertEqual(repeat["copyOptions"]["original"], ["BACK FOR", "MORE."])
        self.assertIn("37", repeat["actualCardText"]["text"])
        self.assertIn("ALL-TIME FOMO BADGE", rows["fomo-audience"]["actualCardText"]["text"])
        self.assertIn("1,479", rows["summary"]["actualCardText"]["text"])
        self.assertEqual(rows["fomo-thesis"]["actualCardText"]["headline"], ["CALLED IT."])
        self.assertIn("+27,566.2%", rows["fomo-thesis"]["actualCardText"]["text"])
        self.assertIn("+$411,089.48", rows["fomo-thesis"]["actualCardText"]["text"])

    def test_single_line_editorial_thesis_is_split_at_the_sentence_boundary(self):
        model = frank()
        thesis = next(c for c in model["cards"] if c["id"] == "fomo-thesis")
        thesis["editorialHeadline"] = ["YOUR WORDS. ON RECORD."]
        rows = {c["id"]: c for c in candidate_state(model)["candidates"]}
        self.assertEqual(rows["fomo-thesis"]["actualCardText"]["headline"], ["YOUR WORDS.", "ON RECORD."])

    def test_complete_deck_review_sees_no_repeated_trades_and_matching_recap(self):
        client = FakeDecider()
        with tempfile.TemporaryDirectory() as root:
            result = Editor(root).curate(frank(), client=client)
        self.assertEqual(client.requests, 2)
        for deck in client.review_state["completeDecks"].values():
            self.assertEqual(deck[0]["id"], "cover")
            self.assertEqual(deck[-1]["id"], "summary")
            seen = set()
            for card in deck[1:-1]:
                self.assertFalse(seen.intersection(card["linkedTradeIds"]))
                seen.update(card["linkedTradeIds"])
                self.assertTrue(card["actualCardText"]["headline"])
            summary = deck[-1]["facts"]
            for key in ("highlight", "toughest"):
                if summary[key]: self.assertIn(summary[key]["id"], seen)
            self.assertTrue(any(card["id"]=="fomo-audience" for card in deck))
            self.assertTrue(any(card["id"]=="fomo-thesis" for card in deck))
            self.assertFalse(any(card["id"]=="fomo-gain-8f846848-7ee9-4434-b6bd-872e7ebd8cab" for card in deck))
        self.assertTrue(next(c for c in result["cards"] if c["id"]=="summary")["values"]["recapAligned"])

    def test_rejected_whole_deck_keeps_the_previous_published_plan(self):
        model = frank()
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root)
            editor.curate(model, client=FakeDecider())
            before=editor.path(model).read_bytes()
            client=FakeDecider()
            original=client.review_decks
            def reject(options):
                response=original(options)
                for k,v in response["answers"].items():
                    if k.endswith("_supported"):v["noul"]=.1
                return response
            client.review_decks=reject
            result=editor.curate(model,refresh=True,client=client)
            self.assertTrue(result['editorial']['retainedAfterRejectedReview'])
            self.assertEqual(editor.path(model).read_bytes(),before)

    def test_retry_after_deck_failure_reuses_completed_candidate_judgments(self):
        model=frank()
        with tempfile.TemporaryDirectory() as root:
            editor=Editor(root)
            first=FakeDecider()
            first.review_decks=lambda options: (_ for _ in ()).throw(EditorialError('unavailable','fixture timeout'))
            with self.assertRaises(EditorialError):editor.curate(model,client=first)
            self.assertFalse(editor.path(model).exists())
            second=FakeDecider()
            second.evaluate=lambda model: (_ for _ in ()).throw(AssertionError('Candidate stage charged twice'))
            result=editor.curate(model,client=second)
            self.assertTrue(result['editorial']['candidateCacheHit'])
            self.assertEqual(second.requests,1)

    def test_reader_recap_changes_when_a_user_removes_a_selected_story(self):
        from baglore.editorial import align_recap
        model=frank()
        ids={'cover','fomo-audience','fomo-thesis','fomo-gain-2bbfad16-671e-4590-be6a-532395d872d7','fomo-losses','summary'}
        cards=[c for c in model['cards'] if c['id'] in ids]
        model=align_recap(model,[c for c in cards if c['id'] not in ('cover','summary')])
        cards=[c for c in model['cards'] if c['id'] in ids]
        script="""import {recapSelection} from './web/recap.js';let data='';for await(const part of process.stdin)data+=part;const cards=JSON.parse(data);const summary=rows=>recapSelection(rows).find(c=>c.id==='summary').values;console.log(JSON.stringify({all:summary(cards),edited:summary(cards.filter(c=>!['fomo-thesis','fomo-audience','fomo-losses'].includes(c.id)))}));"""
        response=subprocess.run(['node','--input-type=module','-e',script],input=json.dumps(cards).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=ROOT,check=True)
        result=json.loads(response.stdout)
        self.assertEqual(result['all']['highlight']['token']['label'],'$MEME')
        self.assertEqual(result['edited']['highlight']['token']['label'],'$MOLT')
        self.assertIsNone(result['edited']['toughest'])
        self.assertIsNone(result['edited']['socialBadgeLabel'])


class DeciderHttpTests(unittest.TestCase):
    def test_pinned_decisions_endpoint_no_search_and_key_only_in_header(self):
        model = frank()
        with patch("baglore.editorial.api_key", return_value="fixture-secret"), patch("baglore.editorial.build_opener") as factory:
            factory.return_value.open.return_value = Response(reply_for(model))
            client = Decider("unused")
            reply = client.evaluate(model)
            request = factory.return_value.open.call_args.args[0]
            body = json.loads(request.data)
            self.assertEqual(request.full_url, ENDPOINT)
            self.assertEqual(body["model"], MODEL)
            self.assertNotIn("mode", body)
            self.assertNotIn("fixture-secret", request.data.decode())
            self.assertEqual(request.get_header("Authorization"), "Bearer fixture-secret")
            self.assertEqual(client.requests, 1)
            self.assertEqual(reply["usage"]["input_tokens"], 10000)

    def test_invalid_distributions_missing_answers_and_unoffered_choices_are_errors(self):
        model = frank()
        questions = questions_for(model)
        base = reply_for(model)
        cases = []
        v = deepcopy(base);v["model"] = "pplx-decider-latest";cases.append(v)
        v = deepcopy(base);del v["answers"]["c0_fit"];cases.append(v)
        v = deepcopy(base);v["answers"]["c0_copy"]["choice"] = "new headline";cases.append(v)
        v = deepcopy(base);v["answers"]["c0_value"]["score"] = 4;cases.append(v)
        v = deepcopy(base);v["answers"]["c0_fit"]["noul"] = float("nan");cases.append(v)
        for value in cases:
            with self.subTest(value=value.get("model")), self.assertRaises(EditorialError): validate_response(value, questions)

    def test_missing_key_stops_before_network_and_http_errors_do_not_echo_body(self):
        with patch("baglore.editorial.api_key", return_value=""), patch("baglore.editorial.build_opener") as factory:
            with self.assertRaises(EditorialError): Decider("unused").evaluate(frank())
            factory.assert_not_called()
        with patch("baglore.editorial.api_key", return_value="fixture-secret"), patch("baglore.editorial.build_opener") as factory:
            factory.return_value.open.side_effect = HTTPError(ENDPOINT, 401, "fixture-secret", {}, io.BytesIO(b"fixture-secret"))
            with self.assertRaises(EditorialError) as caught: Decider("unused").evaluate(frank())
            self.assertNotIn("fixture-secret", str(caught.exception))

    def test_payload_cap_prevents_a_request_and_rate_limit_retries_are_bounded(self):
        with patch("baglore.editorial.api_key", return_value="fixture-secret"), patch("baglore.editorial.MAX_BYTES", 1), patch("baglore.editorial.build_opener") as factory:
            with self.assertRaises(EditorialError): Decider("unused").evaluate(frank())
            factory.assert_not_called()
        with patch("baglore.editorial.api_key", return_value="fixture-secret"), patch("baglore.editorial.build_opener") as factory, patch("baglore.editorial.time.sleep"):
            factory.return_value.open.side_effect = [HTTPError(ENDPOINT, 429, "slow down", {"Retry-After":"0"}, None), HTTPError(ENDPOINT, 429, "slow down", {"Retry-After":"0"}, None)]
            client = Decider("unused")
            with self.assertRaises(EditorialError): client.evaluate(frank())
            self.assertEqual(client.requests, 2)


if __name__ == "__main__": unittest.main()
