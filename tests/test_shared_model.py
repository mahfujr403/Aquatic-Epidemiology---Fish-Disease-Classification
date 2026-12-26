"""Two visitors at the same time each get the result of their own photo. The model is a stand-in."""

import sys
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import numpy as np

from aquadiag import model_loader


class StandInInterpreter:
    """Keeps the last photo until the answer is read, like the real one."""

    loaded = 0

    def __init__(self, model_path):
        time.sleep(0.05)
        StandInInterpreter.loaded += 1

    def allocate_tensors(self):
        pass

    def get_input_details(self):
        return [{"index": 0, "dtype": np.float32}]

    get_output_details = get_input_details

    def set_tensor(self, _index, photo):
        self.photo = photo

    def invoke(self):
        time.sleep(0.005)

    def get_tensor(self, _index):
        return self.photo[:, 0, 0, :1]


class SharedModelTests(unittest.TestCase):
    def setUp(self):
        StandInInterpreter.loaded = 0
        runtime = types.ModuleType("tflite_runtime")
        runtime.interpreter = types.ModuleType("tflite_runtime.interpreter")
        runtime.interpreter.Interpreter = StandInInterpreter
        for replaced in (
            patch.dict(sys.modules, {"tflite_runtime": runtime, "tflite_runtime.interpreter": runtime.interpreter}),
            patch.object(model_loader, "model", None),
            patch.object(model_loader, "download_model", lambda: "stand-in.tflite"),
        ):
            replaced.start()
            self.addCleanup(replaced.stop)

    def test_requests_at_the_same_time_do_not_mix_results(self):
        model = model_loader.get_model()

        def analyse(number):
            return float(model.predict(np.full((1, 2, 2, 3), number, dtype=np.float32))[0, 0])

        with ThreadPoolExecutor(20) as visitors:
            self.assertEqual(list(visitors.map(analyse, range(20))), list(range(20)))

    def test_first_requests_at_the_same_time_load_the_model_once(self):
        with ThreadPoolExecutor(5) as visitors:
            models = list(visitors.map(lambda _: model_loader.get_model(), range(5)))
        self.assertEqual(StandInInterpreter.loaded, 1)
        self.assertEqual(len(set(map(id, models))), 1)


if __name__ == "__main__":
    unittest.main()
