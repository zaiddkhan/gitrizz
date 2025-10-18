import json
import re
from typing import List, Optional, Dict, Any, Callable
from dataclasses import dataclass, field


@dataclass
class ASTNode:
    """Represents a node in the Abstract Syntax Tree"""
    type: str
    value: Optional[Any] = None
    children: List['ASTNode'] = field(default_factory=list)
    start: int = 0
    end: int = 0
    
    def to_dict(self) -> Dict[Any,Any]:
        """Convert AST node to dictionary for JSON serialization"""
        result = {
            'type': self.type,
            'value': self.value,
            'start': self.start,
            'end': self.end
        }
        if self.children:
            result['children'] = [child.to_dict() for child in self.children]
        return result


class BaseParser:
    """Base parser class that all language parsers inherit from"""
    
    def parse(self, code: str) -> ASTNode:
        raise NotImplementedError("Subclasses must implement parse()")


class JavaScriptParser(BaseParser):
    """Parser for JavaScript code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('program', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Function declarations
            if line.startswith('function'):
                match = re.match(r'function\s+(\w+)\s*\((.*?)\)', line)
                if match:
                    fn_node = ASTNode('function_declaration', match.group(1), [
                        ASTNode('identifier', match.group(1)),
                        ASTNode('parameters', match.group(2))
                    ])
                    root.children.append(fn_node)
            
            # Variable declarations
            elif line.startswith(('const', 'let', 'var')):
                match = re.match(r'(const|let|var)\s+(\w+)\s*=\s*(.+)', line)
                if match:
                    var_node = ASTNode('variable_declaration', match.group(2), [
                        ASTNode('identifier', match.group(2)),
                        ASTNode('initializer', match.group(3).rstrip(';').strip())
                    ])
                    root.children.append(var_node)
            
            # Function calls
            elif '(' in line and not line.startswith('//'):
                match = re.match(r'(\w+)\s*\((.*?)\)', line)
                if match:
                    call_node = ASTNode('call_expression', match.group(1), [
                        ASTNode('identifier', match.group(1)),
                        ASTNode('arguments', match.group(2))
                    ])
                    root.children.append(call_node)
        
        return root


class PythonParser(BaseParser):
    """Parser for Python code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('module', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed or trimmed.startswith('#'):
                continue
            
            # Function definitions
            if trimmed.startswith('def '):
                match = re.match(r'def\s+(\w+)\s*\((.*?)\)', trimmed)
                if match:
                    fn_node = ASTNode('function_def', match.group(1), [
                        ASTNode('name', match.group(1)),
                        ASTNode('args', match.group(2))
                    ])
                    root.children.append(fn_node)
            
            # Class definitions
            elif trimmed.startswith('class '):
                match = re.match(r'class\s+(\w+)', trimmed)
                if match:
                    class_node = ASTNode('class_def', match.group(1), [
                        ASTNode('name', match.group(1))
                    ])
                    root.children.append(class_node)
            
            # Assignments
            elif '=' in trimmed and not trimmed.startswith('if'):
                match = re.match(r'(\w+)\s*=\s*(.+)', trimmed)
                if match:
                    assign_node = ASTNode('assignment', match.group(1), [
                        ASTNode('target', match.group(1)),
                        ASTNode('value', match.group(2))
                    ])
                    root.children.append(assign_node)
        
        return root


class ReactParser(BaseParser):
    """Parser for React/JSX code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('react_component', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed:
                continue
            
            # Component declarations
            if re.match(r'^(export\s+)?(default\s+)?function\s+\w+', trimmed) or \
               re.match(r'^const\s+\w+\s*=\s*\(', trimmed):
                match = re.search(r'(?:function|const)\s+(\w+)', trimmed)
                if match:
                    comp_node = ASTNode('component_declaration', match.group(1), [
                        ASTNode('name', match.group(1)),
                        ASTNode('type', 'functional')
                    ])
                    root.children.append(comp_node)
            
            # JSX elements
            if re.search(r'<(\w+)', trimmed):
                match = re.search(r'<(\w+)', trimmed)
                if match:
                    jsx_node = ASTNode('jsx_element', match.group(1), [
                        ASTNode('tag_name', match.group(1))
                    ])
                    root.children.append(jsx_node)
            
            # Hooks
            if 'useState' in trimmed or 'useEffect' in trimmed or 'useCallback' in trimmed:
                match = re.search(r'use(\w+)', trimmed)
                if match:
                    hook_node = ASTNode('hook_call', f'use{match.group(1)}', [
                        ASTNode('hook_type', match.group(1))
                    ])
                    root.children.append(hook_node)
        
        return root


class NextJSParser(BaseParser):
    """Parser for Next.js code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('nextjs_page', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed:
                continue
            
            # Page component
            if re.match(r'^export\s+default\s+function\s+(\w+)', trimmed):
                match = re.search(r'function\s+(\w+)', trimmed)
                if match:
                    page_node = ASTNode('page_component', match.group(1), [
                        ASTNode('name', match.group(1))
                    ])
                    root.children.append(page_node)
            
            # Data fetching methods
            if 'getServerSideProps' in trimmed or 'getStaticProps' in trimmed:
                match = re.search(r'get(\w+Props)', trimmed)
                if match:
                    data_node = ASTNode('data_fetching', match.group(0), [
                        ASTNode('method', match.group(0))
                    ])
                    root.children.append(data_node)
            
            # Router usage
            if 'useRouter' in trimmed or 'router.' in trimmed:
                router_node = ASTNode('router_usage', 'useRouter')
                root.children.append(router_node)
        
        return root


class RustParser(BaseParser):
    """Parser for Rust code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('crate', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed or trimmed.startswith('//'):
                continue
            
            # Function declarations
            if trimmed.startswith('fn '):
                match = re.match(r'fn\s+(\w+)\s*\((.*?)\)', trimmed)
                if match:
                    fn_node = ASTNode('function_item', match.group(1), [
                        ASTNode('identifier', match.group(1)),
                        ASTNode('parameters', match.group(2))
                    ])
                    root.children.append(fn_node)
            
            # Struct declarations
            elif trimmed.startswith('struct '):
                match = re.match(r'struct\s+(\w+)', trimmed)
                if match:
                    struct_node = ASTNode('struct_item', match.group(1), [
                        ASTNode('name', match.group(1))
                    ])
                    root.children.append(struct_node)
            
            # Impl blocks
            elif trimmed.startswith('impl '):
                match = re.match(r'impl\s+(\w+)', trimmed)
                if match:
                    impl_node = ASTNode('impl_item', match.group(1), [
                        ASTNode('type', match.group(1))
                    ])
                    root.children.append(impl_node)
            
            # Let declarations
            elif trimmed.startswith('let '):
                match = re.match(r'let\s+(mut\s+)?(\w+)', trimmed)
                if match:
                    let_node = ASTNode('let_declaration', match.group(2), [
                        ASTNode('identifier', match.group(2)),
                        ASTNode('mutable', 'true' if match.group(1) else 'false')
                    ])
                    root.children.append(let_node)
            
            # Use statements
            elif trimmed.startswith('use '):
                match = re.match(r'use\s+([\w:]+)', trimmed)
                if match:
                    use_node = ASTNode('use_declaration', match.group(1))
                    root.children.append(use_node)
        
        return root


class CSharpParser(BaseParser):
    """Parser for C# code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('compilation_unit', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed or trimmed.startswith('//'):
                continue
            
            # Namespace declarations
            if trimmed.startswith('namespace '):
                match = re.match(r'namespace\s+([\w.]+)', trimmed)
                if match:
                    ns_node = ASTNode('namespace_declaration', match.group(1))
                    root.children.append(ns_node)
            
            # Class/Interface/Struct declarations
            elif re.match(r'^(public\s+)?(class|interface|struct)\s+\w+', trimmed):
                match = re.search(r'(class|interface|struct)\s+(\w+)', trimmed)
                if match:
                    class_node = ASTNode(f'{match.group(1)}_declaration', match.group(2), [
                        ASTNode('name', match.group(2))
                    ])
                    root.children.append(class_node)
            
            # Method declarations
            elif re.search(r'(public|private|protected|internal)\s+\w+\s+\w+\s*\(', trimmed):
                match = re.search(r'\s+(\w+)\s+(\w+)\s*\(', trimmed)
                if match:
                    method_node = ASTNode('method_declaration', match.group(2), [
                        ASTNode('return_type', match.group(1)),
                        ASTNode('name', match.group(2))
                    ])
                    root.children.append(method_node)
            
            # Using directives
            elif trimmed.startswith('using '):
                match = re.match(r'using\s+([\w.]+)', trimmed)
                if match:
                    using_node = ASTNode('using_directive', match.group(1))
                    root.children.append(using_node)
        
        return root


class GoParser(BaseParser):
    """Parser for Go code"""
    
    def parse(self, code: str) -> ASTNode:
        root = ASTNode('source_file', None, [], 0, len(code))
        lines = code.split('\n')
        
        for line in lines:
            trimmed = line.strip()
            if not trimmed or trimmed.startswith('//'):
                continue
            
            # Package declaration
            if trimmed.startswith('package '):
                match = re.match(r'package\s+(\w+)', trimmed)
                if match:
                    pkg_node = ASTNode('package_clause', match.group(1))
                    root.children.append(pkg_node)
            
            # Import declarations
            elif trimmed.startswith('import '):
                match = re.search(r'import\s+"([^"]+)"', trimmed)
                if match:
                    import_node = ASTNode('import_declaration', match.group(1))
                    root.children.append(import_node)
            
            # Function declarations
            elif trimmed.startswith('func '):
                match = re.match(r'func\s+(?:\(.*?\)\s+)?(\w+)\s*\((.*?)\)', trimmed)
                if match:
                    fn_node = ASTNode('function_declaration', match.group(1), [
                        ASTNode('name', match.group(1)),
                        ASTNode('parameters', match.group(2))
                    ])
                    root.children.append(fn_node)
            
            # Struct declarations
            elif trimmed.startswith('type ') and 'struct' in trimmed:
                match = re.match(r'type\s+(\w+)\s+struct', trimmed)
                if match:
                    struct_node = ASTNode('struct_type', match.group(1), [
                        ASTNode('name', match.group(1))
                    ])
                    root.children.append(struct_node)
            
            # Short variable declarations
            elif ':=' in trimmed:
                match = re.match(r'(\w+)\s*:=', trimmed)
                if match:
                    short_var = ASTNode('short_var_declaration', match.group(1))
                    root.children.append(short_var)
        
        return root


class JSONParser(BaseParser):
    """Parser for JSON"""
    
    def parse(self, code: str) -> ASTNode:
        try:
            obj = json.loads(code)
            return self._object_to_ast(obj, 'root')
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON Parse Error: {e}")
    
    def _object_to_ast(self, obj: Any, name: str = 'object') -> ASTNode:
        if not isinstance(obj, (dict, list)):
            return ASTNode('literal', obj)
        
        if isinstance(obj, list):
            children = [self._object_to_ast(item, f'[{i}]') for i, item in enumerate(obj)]
            return ASTNode('array', None, children)
        
        children = []
        for key, value in obj.items():
            value_node = self._object_to_ast(value, key)
            prop_node = ASTNode('property', key, [
                ASTNode('key', key),
                value_node
            ])
            children.append(prop_node)
        
        return ASTNode('object', name, children)


class UniversalParser:
    """Universal parser that can parse multiple languages"""
    
    def __init__(self):
        self.parsers: Dict[str, BaseParser] = {
            'javascript': JavaScriptParser(),
            'python': PythonParser(),
            'react': ReactParser(),
            'nextjs': NextJSParser(),
            'rust': RustParser(),
            'csharp': CSharpParser(),
            'go': GoParser(),
            'json': JSONParser()
        }
    
    def parse(self, code: str, language: str) -> ASTNode:
        """Parse code in the specified language"""
        parser = self.parsers.get(language.lower())
        if not parser:
            raise ValueError(f"Unsupported language: {language}")
        return parser.parse(code)
    
    def get_supported_languages(self) -> List[str]:
        """Get list of supported languages"""
        return list(self.parsers.keys())

