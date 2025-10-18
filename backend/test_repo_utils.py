"""
Test module for repo_utils.py functions.
Tests the zipball download and extraction functionality.

MODULE-LEVEL KNOWLEDGE GRAPH USING MULTILSPY:
This module now includes integration with multilspy to build a high-level
module knowledge graph showing:
- Which modules exist in the repository
- Which modules import which other modules
- Module-level symbols (classes, functions)
- Inter-module dependencies and connections

The multilspy integration provides LSP-based static analysis for:
- Python, Java, Rust, and C# repositories
- Falls back to simple static analysis if LSP server fails
- Outputs a JSON knowledge graph showing module relationships
"""

import asyncio
import os
import json
import tiktoken
from typing import Any, Dict, List, Tuple
from utils.repo_utils import _process_input, extract_zip_contents
from fastapi import HTTPException
from utils.universal_parser import UniversalParser, ASTNode
from dotenv import load_dotenv
from multilspy import SyncLanguageServer
from multilspy.multilspy_config import MultilspyConfig
from multilspy.multilspy_logger import MultilspyLogger
from pathlib import Path
from collections import defaultdict

# Load environment variables from .env file
load_dotenv()



def detect_language(file_path: str) -> str | None:
    """
    Detect the programming language based on file extension.
    Returns the language name that matches UniversalParser's supported languages.
    """
    extension_map = {
        '.js': 'javascript',
        '.jsx': 'react',
        '.ts': 'javascript',
        '.tsx': 'react',
        '.py': 'python',
        '.rs': 'rust',
        '.cs': 'csharp',
        '.go': 'go',
        '.json': 'json',
    }

    # Get file extension
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()

    # Special case: detect Next.js files
    if ext in ['.js', '.jsx', '.ts', '.tsx']:
        # Check if it's in Next.js specific directories
        if '/pages/' in file_path or '/app/' in file_path or 'next.config' in file_path:
            return 'nextjs'

    return extension_map.get(ext, None)


def parse_file_to_ast(file_path: str, content: str, parser: UniversalParser) -> Dict[Any,Any]:
    """
    Parse a file's content to AST using the universal parser.
    Returns a dict with file info and AST if successful, or error info if parsing fails.
    """
    language = detect_language(file_path)

    if language is None:
        return {
            'file_path': file_path,
            'language': 'unknown',
            'status': 'skipped',
            'reason': 'Unsupported file type'
        }

    try:
        ast_node = parser.parse(content, language)
        return {
            'file_path': file_path,
            'language': language,
            'status': 'success',
            'ast': ast_node.to_dict()
        }
    except Exception as e:
        return {
            'file_path': file_path,
            'language': language,
            'status': 'error',
            'error': str(e)
        }

def detect_repo_language(files: List[Dict[Any, Any]]) -> str:
    """
    Detect the primary programming language of the repository.
    Returns language name compatible with multilspy.
    """
    extension_count = defaultdict(int)

    # Count file extensions
    for file_info in files:
        file_path = file_info['path']
        ext = Path(file_path).suffix.lower()
        extension_count[ext] += 1

    # Map extensions to multilspy supported languages
    language_map = {
        '.py': 'python',
        '.java': 'java',
        '.rs': 'rust',
        '.cs': 'csharp',
        '.js': 'python',  # Fallback to python for JS (multilspy doesn't support JS directly)
        '.ts': 'python',
        '.jsx': 'python',
        '.tsx': 'python',
    }

    # Find most common supported language
    for ext in sorted(extension_count.keys(), key=lambda x: extension_count[x], reverse=True):
        if ext in language_map:
            detected_lang = language_map[ext]
            print(f"Detected repository language: {detected_lang} (based on {extension_count[ext]} {ext} files)")
            return detected_lang

    # Default to python
    print("Could not detect language, defaulting to python")
    return 'python'


def build_module_knowledge_graph(temp_dir: str, files: List[Dict[Any, Any]], language: str = 'python') -> Dict[Any, Any]:
    """
    Build a high-level module knowledge graph using multilspy.
    Returns a graph showing which modules are connected to which modules.
    """
    print(f"\n{'=' * 60}")
    print("Building Module-Level Knowledge Graph with multilspy")
    print(f"{'=' * 60}\n")

    # Initialize multilspy
    config = MultilspyConfig.from_dict({"code_language": language})
    logger = MultilspyLogger()

    # Module graph structure
    module_graph = {
        "modules": {},  # module_path: {symbols, imports, exports}
        "connections": []  # {source, target, type}
    }

    try:
        print(f"Initializing {language} Language Server...")
        lsp = SyncLanguageServer.create(config, logger, temp_dir)

        with lsp.start_server() as server:
            print("✓ Language Server started successfully\n")

            # Filter files by language
            relevant_files = []
            if language == 'python':
                relevant_files = [f for f in files if f['path'].endswith('.py')]
            elif language == 'java':
                relevant_files = [f for f in files if f['path'].endswith('.java')]
            elif language == 'rust':
                relevant_files = [f for f in files if f['path'].endswith('.rs')]
            elif language == 'csharp':
                relevant_files = [f for f in files if f['path'].endswith('.cs')]

            print(f"Analyzing {len(relevant_files)} {language} files...\n")

            # Process each file
            for idx, file_info in enumerate(relevant_files[:50], 1):  # Limit to 50 files for demo
                file_path = file_info['path']
                print(f"[{idx}/{min(50, len(relevant_files))}] Analyzing: {file_path}")

                try:
                    # Open the file in LSP
                    with open(file_info['full_path'], 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()

                    lsp.open_file(file_path)

                    # Request document symbols
                    symbols = lsp.request_document_symbols(file_path)

                    # Extract module information
                    module_info = {
                        "path": file_path,
                        "symbols": [],
                        "imports": [],
                        "classes": [],
                        "functions": []
                    }

                    if symbols:
                        for symbol in symbols:
                            symbol_info = {
                                "name": symbol.get("name", ""),
                                "kind": symbol.get("kind", ""),
                                "range": symbol.get("range", {})
                            }
                            module_info["symbols"].append(symbol_info)

                            # Categorize symbols
                            kind = symbol.get("kind", 0)
                            name = symbol.get("name", "")

                            # LSP Symbol Kinds: Class=5, Function/Method=6,12, Module/Namespace=2,3
                            if kind == 5:  # Class
                                module_info["classes"].append(name)
                            elif kind in [6, 12]:  # Function or Method
                                module_info["functions"].append(name)
                            elif kind in [2, 3, 9]:  # Module, Namespace, or Package
                                module_info["imports"].append(name)

                    # Parse imports from content (language-specific)
                    if language == 'python':
                        imports = extract_python_imports(content)
                        module_info["imports"].extend(imports)

                    module_graph["modules"][file_path] = module_info

                    print(f"  ✓ Found: {len(module_info['classes'])} classes, "
                          f"{len(module_info['functions'])} functions, "
                          f"{len(module_info['imports'])} imports")

                except Exception as e:
                    print(f"  ✗ Error analyzing {file_path}: {type(e).__name__}: {str(e)}")
                    continue

            print(f"\n✓ Module analysis complete!")

            # Build connections between modules
            print(f"\nBuilding module connections...")
            build_module_connections(module_graph, relevant_files)

    except Exception as e:
        print(f"✗ Error initializing Language Server: {type(e).__name__}: {str(e)}")
        print(f"Falling back to simple static analysis...")
        # Fallback to simple import extraction
        module_graph = build_simple_module_graph(files, language)

    return module_graph


def extract_python_imports(content: str) -> List[str]:
    """Extract import statements from Python code."""
    imports = []
    lines = content.split('\n')

    for line in lines:
        line = line.strip()
        # Handle 'import module'
        if line.startswith('import ') and not line.startswith('import ('):
            parts = line.replace('import ', '').split(',')
            for part in parts:
                module = part.strip().split(' as ')[0].split('.')[0]
                if module:
                    imports.append(module)
        # Handle 'from module import'
        elif line.startswith('from ') and ' import ' in line:
            module = line.split(' import ')[0].replace('from ', '').strip().split('.')[0]
            if module and module != '.':
                imports.append(module)

    return list(set(imports))  # Remove duplicates


def build_module_connections(module_graph: Dict[Any, Any], files: List[Dict[Any, Any]]):
    """Build connections between modules based on imports."""
    file_map = {Path(f['path']).stem: f['path'] for f in files}

    for module_path, module_info in module_graph["modules"].items():
        module_name = Path(module_path).stem

        for imported_module in module_info.get("imports", []):
            # Find matching module in the repository
            if imported_module in file_map:
                target_path = file_map[imported_module]
                module_graph["connections"].append({
                    "source": module_path,
                    "target": target_path,
                    "type": "imports",
                    "imported_module": imported_module
                })


def build_simple_module_graph(files: List[Dict[Any, Any]], language: str) -> Dict[Any, Any]:
    """
    Fallback: Build a simple module graph using static analysis (no LSP).
    """
    module_graph = {
        "modules": {},
        "connections": []
    }

    # Filter files by language
    relevant_files = []
    if language == 'python':
        relevant_files = [f for f in files if f['path'].endswith('.py')]

    print(f"Using static analysis for {len(relevant_files)} files...")

    for file_info in relevant_files[:50]:  # Limit to 50 files
        file_path = file_info['path']

        try:
            with open(file_info['full_path'], 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            imports = extract_python_imports(content)

            module_graph["modules"][file_path] = {
                "path": file_path,
                "imports": imports,
                "symbols": []
            }

        except Exception as e:
            continue

    # Build connections
    build_module_connections(module_graph, relevant_files)

    return module_graph


class ChunkedASTProcessor:
    def __init__(self, max_tokens_per_chunk=6000):
        self.max_tokens = max_tokens_per_chunk
        self.encoder = tiktoken.get_encoding("cl100k_base")
        self.global_context = {
            "symbols": {},      # Global symbol table
            "dependencies": {},  # Cross-file dependencies
            "hierarchy": {},     # Class/module hierarchy
            "processed_files": []
        }
        
    def estimate_tokens(self, content: str) -> int:
        """Estimate token count for content"""
        return len(self.encoder.encode(content))
    
    def _estimate_file_tokens(self, file_info: Dict[Any,Any]) -> int:
        """Estimate tokens for a file"""
        # Read file content if needed
        if 'content' not in file_info:
            try:
                with open(file_info['full_path'], 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                return self.estimate_tokens(content)
            except:
                return 1000  # Default estimate if can't read
        return self.estimate_tokens(file_info.get('content', ''))
    
    def create_smart_chunks(self, files: List[Dict[Any,Any]]) -> List[List[Dict[Any,Any]]]:
        """Group related files together within token limits"""
        chunks = []
        current_chunk = []
        current_size = 0
        
        # Sort files by directory to keep related files together
        sorted_files = sorted(files, key=lambda f: f['path'])
        
        for file in sorted_files:
            estimated_tokens = self._estimate_file_tokens(file)
            
            if current_size + estimated_tokens > self.max_tokens:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = [file]
                current_size = estimated_tokens
            else:
                current_chunk.append(file)
                current_size += estimated_tokens
        
        if current_chunk:
            chunks.append(current_chunk)
        
        return chunks
    
    def get_relevant_context(self, chunk: List[Dict[Any, Any]]) -> Dict[Any, Any]:
        """Get relevant context for processing current chunk"""
        # Extract file paths in current chunk
        chunk_paths = [f['path'] for f in chunk]
        
        # Find related symbols from previous chunks
        relevant_context = {
            "known_classes": [],
            "known_functions": [],
            "known_imports": []
        }
        
        # Add symbols that might be referenced
        for file_path in self.global_context.get("processed_files", []):
            if file_path not in chunk_paths:
                file_symbols = self.global_context["symbols"].get(file_path, {})
                relevant_context["known_classes"].extend(file_symbols.get("classes", []))
                relevant_context["known_functions"].extend(file_symbols.get("functions", []))
        
        return relevant_context
    
    def update_global_context(self, chunk_result: Dict[Any,Any]):
        """Update global context with chunk processing results"""
        for file_path, symbols in chunk_result.get("symbols", {}).items():
            self.global_context["symbols"][file_path] = symbols
            if file_path not in self.global_context["processed_files"]:
                self.global_context["processed_files"].append(file_path)
        
        # Update dependencies
        for dep in chunk_result.get("dependencies", []):
            source = dep.get("source")
            if source:
                if source not in self.global_context["dependencies"]:
                    self.global_context["dependencies"][source] = []
                self.global_context["dependencies"][source].append(dep.get("target"))
    
    def consolidate_context(self):
        """Periodically consolidate context to prevent memory bloat"""
        # Keep only essential information
        if len(self.global_context["processed_files"]) > 100:
            # Keep only public interfaces and major symbols
            for file_path in list(self.global_context["symbols"].keys())[:50]:
                symbols = self.global_context["symbols"][file_path]
                # Keep only public methods and classes
                symbols["functions"] = [f for f in symbols.get("functions", []) 
                                       if not f.startswith("_")]
                symbols["classes"] = symbols.get("classes", [])[:10]  # Keep top 10 classes


async def test_github_repo_download():
    """Test downloading and extracting a GitHub repository using zipball URL with chunked processing."""
    print("=" * 60)
    print("Testing GitHub Repository Download via Zipball with Chunked Processing")
    print("=" * 60)

    try:
        # Call the _process_input function
        extracted_files, temp_dir, cleanup_dirs = await _process_input(
            repo_url="https://github.com/zaiddkhan/estate-ai/",
            branch="master",
            zip_file=None,
            access_token=None
        )

        # Verify results
        print(f"✓ Download successful!")
        print(f"✓ Extracted {len(extracted_files)} files")
        print(f"✓ Temporary directory: {temp_dir}")

        # ==================================================================
        # BUILD MODULE-LEVEL KNOWLEDGE GRAPH USING MULTILSPY
        # ==================================================================

        # Detect repository language
        detected_language = detect_repo_language(extracted_files)

        # Build module knowledge graph
        module_graph = build_module_knowledge_graph(temp_dir, extracted_files, detected_language)

        # Display and save the module graph
        print(f"\n{'=' * 60}")
        print("MODULE KNOWLEDGE GRAPH SUMMARY")
        print(f"{'=' * 60}\n")

        total_modules = len(module_graph.get("modules", {}))
        total_connections = len(module_graph.get("connections", []))

        print(f"Total Modules Analyzed: {total_modules}")
        print(f"Total Module Connections: {total_connections}\n")

        # Show module details
        print("Module Details:")
        print("-" * 60)
        for module_path, module_info in list(module_graph.get("modules", {}).items())[:10]:
            print(f"\n📦 {module_path}")
            print(f"   Classes: {len(module_info.get('classes', []))}")
            print(f"   Functions: {len(module_info.get('functions', []))}")
            print(f"   Imports: {', '.join(module_info.get('imports', [])[:5])}")

        if total_modules > 10:
            print(f"\n... and {total_modules - 10} more modules")

        # Show connections
        print(f"\n\nModule Connections:")
        print("-" * 60)
        for idx, conn in enumerate(module_graph.get("connections", [])[:15], 1):
            source_name = Path(conn['source']).stem
            target_name = Path(conn['target']).stem
            print(f"{idx}. {source_name} → {target_name} (imports {conn.get('imported_module', '')})")

        if total_connections > 15:
            print(f"\n... and {total_connections - 15} more connections")

        # Save the module graph to JSON
        module_graph_file = "module_knowledge_graph.json"
        with open(module_graph_file, "w") as f:
            json.dump(module_graph, f, indent=2)

        print(f"\n✓ Module knowledge graph saved to {module_graph_file}")
        print(f"{'=' * 60}\n")

        # Initialize chunked processor
        chunk_processor = ChunkedASTProcessor(max_tokens_per_chunk=6000)
        
        # Create chunks
        file_chunks = chunk_processor.create_smart_chunks(extracted_files)
        print(f"\n✓ Created {len(file_chunks)} chunks for processing")
        
        # Initialize parser
        parser = UniversalParser()

        # Note: Graph generation using LLMGraphTransformer has been removed
        # as it required langchain-experimental and langchain-community dependencies

        # Store all AST results
        all_parsed_results = []

        # Process each chunk
        for chunk_idx, chunk in enumerate(file_chunks):
            print(f"\n{'=' * 60}")
            print(f"Processing Chunk {chunk_idx + 1}/{len(file_chunks)}")
            print(f"Files in chunk: {len(chunk)}")
            print(f"{'=' * 60}")
            
            # Get relevant context from previous chunks
            context = chunk_processor.get_relevant_context(chunk)
            print(f"Context: {len(context['known_classes'])} known classes, "
                  f"{len(context['known_functions'])} known functions")
            
            # Parse files in this chunk
            chunk_parsed_results = []
            chunk_symbols = {}
            language_stats = {}
            
            for file_info in chunk:
                file_path = file_info['path']
                full_path = file_info['full_path']
                
                try:
                    with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # Parse to AST
                    result = parse_file_to_ast(file_path, content, parser)
                    chunk_parsed_results.append(result)
                    
                    # Track language statistics
                    lang = result['language']
                    language_stats[lang] = language_stats.get(lang, 0) + 1
                    
                    # Extract symbols for context
                    if result['status'] == 'success' and 'ast' in result:
                        chunk_symbols[file_path] = extract_symbols_from_ast(result['ast'])
                    
                except Exception as e:
                    chunk_parsed_results.append({
                        'file_path': file_path,
                        'language': 'unknown',
                        'status': 'error',
                        'error': f"Failed to read file: {str(e)}"
                    })
            
            # Display chunk statistics
            print(f"\n✓ Parsed {len(chunk_parsed_results)} files in chunk")
            print(f"Language Distribution in chunk:")
            for lang, count in sorted(language_stats.items(), key=lambda x: x[1], reverse=True):
                print(f"  - {lang}: {count} file(s)")
            
            # Store parsed results from this chunk
            all_parsed_results.extend(chunk_parsed_results)

            # Update global context with this chunk's results
            chunk_processor.update_global_context({
                "symbols": chunk_symbols,
                "dependencies": []  # Will be extracted from graph
            })

            # Process successful parses for graph generation
            successful_parses = [r for r in chunk_parsed_results if r['status'] == 'success']
            
            if successful_parses:
                print(f"\n✓ Successfully parsed {len(successful_parses)} files in chunk")

                # Graph generation has been removed (required langchain-experimental)
            
            # Consolidate context periodically
            if chunk_idx % 5 == 0 and chunk_idx > 0:
                chunk_processor.consolidate_context()
                print(f"✓ Consolidated global context at chunk {chunk_idx + 1}")
        
        # Graph generation has been removed (required langchain-experimental)
        print(f"\n{'=' * 60}")
        print("Note: Graph generation was removed after removing langchain-experimental")
        print(f"{'=' * 60}")

        # Print combined AST results
        if all_parsed_results:
            print(f"\n{'=' * 60}")
            print("COMBINED AST RESULTS")
            print(f"{'=' * 60}\n")

            # Create summary statistics
            total_files = len(all_parsed_results)
            success_count = len([r for r in all_parsed_results if r['status'] == 'success'])
            error_count = len([r for r in all_parsed_results if r['status'] == 'error'])
            skipped_count = len([r for r in all_parsed_results if r['status'] == 'skipped'])

            print(f"Total Files Processed: {total_files}")
            print(f"  - Successfully Parsed: {success_count}")
            print(f"  - Errors: {error_count}")
            print(f"  - Skipped: {skipped_count}\n")

            # Save combined AST to file
            ast_output = {
                "total_files": total_files,
                "statistics": {
                    "success": success_count,
                    "error": error_count,
                    "skipped": skipped_count
                },
                "files": all_parsed_results
            }

            with open("combined_ast_results.json", "w") as f:
                json.dump(ast_output, f, indent=2)

            print(f"✓ Combined AST results saved to combined_ast_results.json\n")

            # Print the complete AST
            print(json.dumps(ast_output, indent=2))
            print(f"\n{'=' * 60}")

        # Cleanup
        import shutil
        for dir_path in cleanup_dirs:
            if os.path.exists(dir_path):
                shutil.rmtree(dir_path)
        print(f"✓ Cleanup completed")
        
        print(f"\n✓✓✓ Test Case PASSED with Chunked Processing ✓✓✓")

    except Exception as e:
        print(f"✗ Unexpected error: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        print(f"\n✗✗✗ Test Case FAILED ✗✗✗")


def extract_symbols_from_ast(ast_data: Any) -> Dict[Any,Any]:
    """Extract symbols (classes, functions) from AST"""
    symbols = {
        "classes": [],
        "functions": [],
        "imports": []
    }
    
    # This is a simplified extraction - adapt based on your AST structure
    if isinstance(ast_data, dict):
        if ast_data.get("type") == "ClassDeclaration":
            symbols["classes"].append(ast_data.get("name", ""))
        elif ast_data.get("type") == "FunctionDeclaration":
            symbols["functions"].append(ast_data.get("name", ""))
        elif ast_data.get("type") == "ImportDeclaration":
            symbols["imports"].append(ast_data.get("source", ""))
        
        # Recursively extract from children
        for key, value in ast_data.items():
            if isinstance(value, (dict, list)):
                child_symbols = extract_symbols_from_ast(value)
                symbols["classes"].extend(child_symbols["classes"])
                symbols["functions"].extend(child_symbols["functions"])
                symbols["imports"].extend(child_symbols["imports"])
    
    elif isinstance(ast_data, list):
        for item in ast_data:
            child_symbols = extract_symbols_from_ast(item)
            symbols["classes"].extend(child_symbols["classes"])
            symbols["functions"].extend(child_symbols["functions"])
            symbols["imports"].extend(child_symbols["imports"])
    
    return symbols


def simplify_ast_for_context(ast_data: Any, max_depth: int = 3, current_depth: int = 0) -> Any:
    """Simplify AST to reduce token count while keeping essential structure"""
    if current_depth >= max_depth:
        return {"type": "truncated", "reason": "max_depth"}
    
    if isinstance(ast_data, dict):
        # Keep only essential keys
        essential_keys = ["type", "name", "id", "value", "kind", "params", "body"]
        simplified = {}
        
        for key in essential_keys:
            if key in ast_data:
                if key == "body" and isinstance(ast_data[key], (dict, list)):
                    # Simplify body content
                    simplified[key] = {"type": "body", "items_count": len(ast_data[key]) if isinstance(ast_data[key], list) else 1}
                else:
                    simplified[key] = simplify_ast_for_context(ast_data[key], max_depth, current_depth + 1)
        
        # Add a summary for other keys
        other_keys = set(ast_data.keys()) - set(essential_keys)
        if other_keys:
            simplified["_other_keys"] = list(other_keys)[:5]  # Limit to 5 keys
        
        return simplified
    
    elif isinstance(ast_data, list):
        # Limit list size
        if len(ast_data) > 10:
            return [simplify_ast_for_context(item, max_depth, current_depth + 1) for item in ast_data[:5]] + \
                   [{"type": "truncated", "remaining_items": len(ast_data) - 5}]
        return [simplify_ast_for_context(item, max_depth, current_depth + 1) for item in ast_data]
    
    else:
        return ast_data


# async def test_with_access_token():
#     """Test with GitHub access token (if available)."""
#     print("\n" + "=" * 60)
#     print("Testing with Access Token")
#     print("=" * 60)

#     # Check if GITHUB_ACCESS_TOKEN is set in environment
#     access_token = os.getenv("GITHUB_ACCESS_TOKEN")

#     if not access_token:
#         print("⚠ GITHUB_ACCESS_TOKEN not set in environment")
#         print("Skipping authenticated tests")
#         return

#     print("✓ Access token found")

#     # Test with a private or rate-limit-heavy request
#     try:
#         extracted_files, temp_dir, cleanup_dirs = await _process_input(
#             repo_url="https://github.com/octocat/Hello-World",
#             branch="master",
#             zip_file=None,
#             access_token=access_token
#         )

#         print(f"✓ Authenticated download successful!")
#         print(f"✓ Extracted {len(extracted_files)} files")

#         # Cleanup
#         import shutil
#         for dir_path in cleanup_dirs:
#             if os.path.exists(dir_path):
#                 shutil.rmtree(dir_path)

#         print("\n✓✓✓ Authenticated Test PASSED ✓✓✓")

#     except Exception as e:
#         print(f"✗ Error: {type(e).__name__}: {str(e)}")
#         print("\n✗✗✗ Authenticated Test FAILED ✗✗✗")


# async def test_error_handling():
#     """Test error handling for invalid inputs."""
#     print("\n" + "=" * 60)
#     print("Testing Error Handling")
#     print("=" * 60)

#     error_cases = [
#         {
#             "name": "Invalid repository URL",
#             "repo_url": "https://github.com/nonexistent-user-xyz/nonexistent-repo-xyz",
#             "branch": "main",
#             "expected_error": True
#         },
#         {
#             "name": "Invalid branch",
#             "repo_url": "https://github.com/octocat/Hello-World",
#             "branch": "nonexistent-branch-xyz",
#             "expected_error": True
#         },
#         {
#             "name": "Malformed URL",
#             "repo_url": "https://github.com/invalidurl",
#             "branch": "main",
#             "expected_error": True
#         }
#     ]

#     for idx, test in enumerate(error_cases, 1):
#         print(f"\n--- Error Test {idx}: {test['name']} ---")

#         try:
#             extracted_files, temp_dir, cleanup_dirs = await _process_input(
#                 repo_url=test['repo_url'],
#                 branch="master",
#                 zip_file=None,
#                 access_token=None
#             )

#             # If we get here and expected error, test failed
#             if test['expected_error']:
#                 print(f"✗ Expected error but succeeded")
#                 print(f"\n✗✗✗ Error Test {idx} FAILED ✗✗✗")

#                 # Cleanup
#                 import shutil
#                 for dir_path in cleanup_dirs:
#                     if os.path.exists(dir_path):
#                         shutil.rmtree(dir_path)
#             else:
#                 print(f"✓ Succeeded as expected")
#                 print(f"\n✓✓✓ Error Test {idx} PASSED ✓✓✓")

#         except HTTPException as e:
#             if test['expected_error']:
#                 print(f"✓ Correctly raised HTTPException: {e.status_code} - {e.detail}")
#                 print(f"\n✓✓✓ Error Test {idx} PASSED ✓✓✓")
#             else:
#                 print(f"✗ Unexpected HTTPException: {e.status_code} - {e.detail}")
#                 print(f"\n✗✗✗ Error Test {idx} FAILED ✗✗✗")
#         except Exception as e:
#             print(f"✗ Unexpected exception: {type(e).__name__}: {str(e)}")
#             print(f"\n✗✗✗ Error Test {idx} FAILED ✗✗✗")


async def main():
    """Run all tests."""
    print("\n" + "╔" + "=" * 58 + "╗")
    print("║" + " " * 12 + "REPO UTILS TEST SUITE" + " " * 25 + "║")
    print("╚" + "=" * 58 + "╝")

    # Run test suites
    await test_github_repo_download()
    # await test_with_access_token()
    # await test_error_handling()

    print("\n" + "=" * 60)
    print("All Tests Completed!")
    print("=" * 60)


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
