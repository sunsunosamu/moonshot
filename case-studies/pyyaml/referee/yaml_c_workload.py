"""Run the frozen PyYAML workload unchanged, but with the three entry points bound to the LibYAML classes
that ship in the PyYAML wheel. This is the native path PyYAML already has; safe_load does not use it by default."""
import runpy, sys

import yaml

assert yaml.__with_libyaml__, "this interpreter's PyYAML was built without LibYAML"
yaml.safe_load = lambda s: yaml.load(s, Loader=yaml.CSafeLoader)
yaml.safe_load_all = lambda s: yaml.load_all(s, Loader=yaml.CSafeLoader)
yaml.safe_dump = lambda data, stream=None, **kw: yaml.dump(data, stream, Dumper=yaml.CSafeDumper, **kw)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
