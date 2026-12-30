from weaver.model_alias import candidate
import unittest
def fixture():
    return {"visibility":"PUBLIC","repo_id":"SZLHOLDINGS/synthetic-example","revision":"1"*40,"artifact_sha256":"2"*64,"display_alias":"Example 1B","alias_slug":"example-1b"}
def yes(*_): return True
def no(*_): return False
class AliasTests(unittest.TestCase):
    def test_candidate_never_publish(self):
        r=candidate(fixture(),verify_public=yes,verify_alias=yes)
        self.assertEqual(r["status"],"PUBLIC_CARD_CANDIDATE");self.assertFalse(r["publication_authorized"]);self.assertFalse(r["card"]["production_authorized"])
    def test_private_drops_all(self):
        r=fixture();r["visibility"]="PRIVATE";r["display_alias"]="Private candidate";self.assertIsNone(candidate(r,verify_public=yes,verify_alias=yes)["card"])
    def test_unknown_visibility(self):
        r=fixture();r.pop("visibility");self.assertIsNone(candidate(r,verify_public=yes,verify_alias=yes)["card"])
    def test_missing_verifiers(self):
        self.assertEqual(candidate(fixture())["status"],"HOLD")
    def test_false_verifier(self):
        self.assertEqual(candidate(fixture(),verify_public=no,verify_alias=yes)["status"],"HOLD")
    def test_non_boolean(self):
        self.assertEqual(candidate(fixture(),verify_public=lambda *_:1,verify_alias=yes)["status"],"HOLD")
    def test_alias_bound(self):
        x=fixture(); a=candidate(x,verify_public=yes,verify_alias=yes)["card"]["alias_binding_sha256"];x["display_alias"]="Other name";self.assertNotEqual(a,candidate(x,verify_public=yes,verify_alias=yes)["card"]["alias_binding_sha256"])
    def test_no_private_payload(self):
        x=fixture();x["predictions"]=["private"];x["token"]="private";self.assertNotIn("private",str(candidate(x,verify_public=yes,verify_alias=yes)))
    def test_mutable_revision(self):
        x=fixture();x["revision"]="main";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_markup(self):
        x=fixture();x["display_alias"]="<script>";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_zero_digest(self):
        x=fixture();x["artifact_sha256"]="0"*64;self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_verifier_failure(self):
        def fail(*_): raise RuntimeError()
        self.assertEqual(candidate(fixture(),verify_public=fail,verify_alias=yes)["status"],"HOLD")
    def test_canonical_latin_name(self):
        x=fixture();x["display_alias"]="Sut\u2019i";r=candidate(x,verify_public=yes,verify_alias=yes)
        self.assertEqual(r["card"]["display_alias"],"Sut\u2019i")
    def test_accented_name(self):
        x=fixture();x["display_alias"]="Caf\u00e9";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"PUBLIC_CARD_CANDIDATE")
    def test_decomposed_rejected(self):
        x=fixture();x["display_alias"]="Cafe\u0301";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_bidi_control_rejected(self):
        x=fixture();x["display_alias"]="Example\u202e1B";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_non_latin_confusable_rejected(self):
        x=fixture();x["display_alias"]="Ex\u0430mple";self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
    def test_long_slug_rejected(self):
        x=fixture();x["alias_slug"]="a"*97;self.assertEqual(candidate(x,verify_public=yes,verify_alias=yes)["status"],"HOLD")
if __name__ == "__main__":
    unittest.main()
