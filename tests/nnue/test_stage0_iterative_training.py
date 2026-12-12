from __future__ import annotations
import subprocess
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/run_stage0_iterative_training.sh"
WRAPPER = ROOT / "scripts/run_stage0_training_pipeline.sh"
TRAINER = ROOT / "scripts/train_stage0_nnue.sh"
class Stage0IterativeTrainingTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.source=SCRIPT.read_text(encoding="utf-8")
  cls.wrapper=WRAPPER.read_text(encoding="utf-8")
  cls.trainer=TRAINER.read_text(encoding="utf-8")
 def test_shell_syntax(self):
  for path in (SCRIPT,WRAPPER,TRAINER): subprocess.run(["bash","-n",str(path)],check=True)
 def test_six_generations_and_fixed_lambda(self):
  self.assertIn("readonly TARGET_GENERATION=5 TRAIN_LAMBDA=0.5",self.source)
  self.assertIn("for ((g=COMPLETED+1; g<=TARGET_GENERATION; g++))",self.source)
  self.assertIn('LAMBDA="$TRAIN_LAMBDA"',self.source)
  self.assertIn("LAMBDA:-0.5",self.trainer)
  self.assertIn("value+0 != 0.5",self.trainer)
 def test_gen0_classical_and_scratch(self):
  self.assertIn("use_nnue=false",self.source)
  self.assertIn('from_net="$PARENT_NET"',self.source)
  self.assertIn('COMPLETED=-1 PARENT_NAME=none PARENT_NET=""',self.source)
 def test_next_generation_uses_parent(self):
  self.assertIn('use_nnue=true parent_sha="$(sha "$PARENT_NET")" eval_file="$PARENT_NET"',self.source)
  self.assertIn('RESUME_FROM_NET="$from_net"',self.source)
  self.assertIn('PARENT_NET="$candidate"',self.source)
 def test_resume_hashes_and_no_strength_gate(self):
  self.assertIn("STAGE0_ITERATIVE_RUN_ID",self.source)
  self.assertIn("parent_network_sha256",self.source)
  self.assertIn("search_eval_sha256",self.source)
  self.assertIn("sha256sum -c",self.source)
  self.assertIn('"strength_comparisons_performed":0',self.source)
 def test_legacy_entrypoint(self):
  self.assertIn("run_stage0_iterative_training.sh",self.wrapper)
if __name__ == "__main__": unittest.main(verbosity=2)
