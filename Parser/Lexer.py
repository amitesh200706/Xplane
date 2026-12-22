from Parser.Visitor import traverse, file_metadata, scope_stack
import tree_sitter_python as tspython
from tree_sitter import Language, Parser

def list_imports(tree):
    imports = []
    for node in tree.root_node.children:
        if node.type == "import_statement":
            for child in node.children:
                if child.type == "dotted_name":
                    imports.append({"module": child.text.decode(), "kind": "import"})
        elif node.type == "import_from_statement":
            module_node = node.child_by_field_name("module_name")
            module = module_node.text.decode() if module_node else None
            names = [c.text.decode() for c in node.children if c.type == "dotted_name" and c != module_node]
            imports.append({"module": module, "names": names, "kind": "from_import"})
    return imports

def lexer(file_path: str):
    PY_LANGUAGE = Language(tspython.language())
    parser = Parser(PY_LANGUAGE)

    entities = []
    
    with open(file_path, encoding="utf-8") as f:
        code = f.read()

            
    tree = parser.parse(code.encode())
    cursor = tree.walk()
    
    traverse(cursor, scope_stack, entities)
    list_of_imports = list_imports(tree)
    src_metadata = file_metadata(file_path, list_of_imports)
    
    
    return src_metadata, entities



    
if __name__ == "__main__":
    src_metadata, entities = lexer("D:/untitled/Rag/embbed.py")

    for entity in entities:
        indent = "    " * entity.depth
        print(f"{indent}Entity: {entity}\n ")
    print(f"File Metadata: {src_metadata}\n")
