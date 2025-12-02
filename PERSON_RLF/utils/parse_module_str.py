import importlib


def parse_module_str(module_str):
    import importlib

    # Nếu module không bắt đầu bằng PERSON_RLF thì tự động thêm vào
    if not module_str.startswith("PERSON_RLF."):
        module_str = "PERSON_RLF." + module_str

    from_modules, imported = module_str.rsplit(".", 1)
    module = importlib.import_module(from_modules)
    return getattr(module, imported)

