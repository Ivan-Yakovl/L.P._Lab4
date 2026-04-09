#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prolog Interpreter
Laboratory Work No.4: Prolog Interpreter in Python
Levels 1 and 2

Supported features:
- Facts and rules
- Variables (uppercase or starting with _)
- Unification with occurs check (optional)
- SLD resolution with backtracking
- Lists: [Head|Tail] syntax
- Built-in predicates: =, \=, member, append, length, is, arithmetic
- Trace mode
"""

import re
from typing import List, Dict, Optional, Tuple, Any, Generator
from dataclasses import dataclass, field
from enum import Enum
import sys


# =========================================================
# 1. TERM CLASSES
# =========================================================

class Term:
    """Base class for all Prolog terms"""
    def __str__(self) -> str:
        return self.to_string()
    
    def to_string(self) -> str:
        raise NotImplementedError
    
    def __eq__(self, other) -> bool:
        return str(self) == str(other)


class Atom(Term):
    """Atom: lowercase name or quoted string"""
    def __init__(self, name: str):
        self.name = name
    
    def to_string(self) -> str:
        return self.name
    
    def __eq__(self, other):
        if not isinstance(other, Atom):
            return False
        return self.name == other.name
    
    def __hash__(self):
        return hash(('atom', self.name))
    
    def __repr__(self):
        return self.name

class Variable(Term):
    """Variable: uppercase or _ followed by letters"""
    def __init__(self, name: str):
        self.name = name
    
    def to_string(self) -> str:
        return self.name
    
    def __eq__(self, other):
        if not isinstance(other, Variable):
            return False
        return self.name == other.name
    
    def __hash__(self):
        return hash(('var', self.name))
    
    def __repr__(self):
        return self.name

class Compound(Term):
    """Compound term: functor(arg1, arg2, ...)"""
    def __init__(self, functor: str, args: List[Term]):
        self.functor = functor
        self.args = args
    
    def to_string(self) -> str:
        if not self.args:
            return self.functor
        args_str = ', '.join(arg.to_string() for arg in self.args)
        return f"{self.functor}({args_str})"
    
    def __eq__(self, other):
        if not isinstance(other, Compound):
            return False
        return self.functor == other.functor and self.args == other.args
    
    def __hash__(self):
        return hash(('compound', self.functor, tuple(self.args)))


class ListTerm(Compound):
    """List: [] or [Head|Tail] or [1,2,3]"""
    def __init__(self, elements: List[Term] = None, head: Term = None, tail: Term = None):
        if elements is not None:
            self.elements = elements
            self.head = elements[0] if elements else None
            self.tail = ListTerm(elements[1:]) if len(elements) > 1 else (Atom('[]') if len(elements) == 1 else Atom('[]'))
        else:
            self.head = head
            self.tail = tail
            self.elements = self._flatten()
    
    def _flatten(self) -> List[Term]:
        result = []
        current = self
        while isinstance(current, ListTerm) and current.head is not None:
            result.append(current.head)
            if isinstance(current.tail, ListTerm):
                current = current.tail
            else:
                break
        return result
    
    def to_string(self) -> str:
        if self.head is None and isinstance(self.tail, Atom) and self.tail.name == '[]':
            return '[]'
        if isinstance(self.tail, Atom) and self.tail.name == '[]':
            elems = [h.to_string() for h in self.elements]
            return '[' + ', '.join(elems) + ']'
        head_str = self.head.to_string() if self.head else ''
        tail_str = self.tail.to_string() if self.tail else ''
        return f'[{head_str}|{tail_str}]'
    
    def __hash__(self):
        return hash(('list', tuple(self.elements)))


@dataclass
class Clause:
    """Rule: head :- body. or Fact: head."""
    head: Compound
    body: List[Compound] = field(default_factory=list)
    
    def is_fact(self) -> bool:
        return len(self.body) == 0
    
    def to_string(self) -> str:
        if self.is_fact():
            return f"{self.head.to_string()}."
        body_str = ', '.join(g.to_string() for g in self.body)
        return f"{self.head.to_string()} :- {body_str}."


# =========================================================
# 2. PARSER
# =========================================================

class TokenType(Enum):
    ATOM = "ATOM"
    VARIABLE = "VARIABLE"
    NUMBER = "NUMBER"
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    LBRACKET = "LBRACKET"
    RBRACKET = "RBRACKET"
    PIPE = "PIPE"
    COMMA = "COMMA"
    PERIOD = "PERIOD"
    COLON = "COLON"
    DASH = "DASH"
    SEMICOLON = "SEMICOLON"
    QUOTE = "QUOTE"
    EOF = "EOF"


@dataclass
class Token:
    type: TokenType
    value: str = ""
    line: int = 0
    col: int = 0


class Lexer:
    """Lexical analyzer for Prolog syntax"""
    
    def __init__(self, text: str):
        self.text = text
        self.pos = 0
        self.line = 1
        self.col = 1
        self.current_char = text[0] if text else None
    
    def advance(self):
        self.pos += 1
        if self.current_char == '\n':
            self.line += 1
            self.col = 1
        else:
            self.col += 1
        if self.pos < len(self.text):
            self.current_char = self.text[self.pos]
        else:
            self.current_char = None
    
    def skip_whitespace(self):
        while self.current_char and self.current_char in ' \t\n\r':
            self.advance()
    
    def skip_comment(self):
        if self.current_char == '%':
            while self.current_char and self.current_char != '\n':
                self.advance()
            self.skip_whitespace()
    
    def get_next_token(self) -> Token:
        self.skip_whitespace()
        self.skip_comment()
        
        if self.current_char is None:
            return Token(TokenType.EOF, line=self.line, col=self.col)
        
        # Variables (uppercase or underscore)
        if self.current_char.isupper() or self.current_char == '_':
            start_pos = self.pos
            start_col = self.col
            start_line = self.line
            while self.current_char and (self.current_char.isalnum() or self.current_char == '_'):
                self.advance()
            value = self.text[start_pos:self.pos]
            return Token(TokenType.VARIABLE, value, start_line, start_col)
        
        # Atoms (lowercase)
        if self.current_char.islower():
            start_pos = self.pos
            start_col = self.col
            start_line = self.line
            while self.current_char and (self.current_char.isalnum() or self.current_char == '_'):
                self.advance()
            value = self.text[start_pos:self.pos]
            return Token(TokenType.ATOM, value, start_line, start_col)
        
        # Numbers
        if self.current_char.isdigit():
            start_pos = self.pos
            start_col = self.col
            start_line = self.line
            while self.current_char and self.current_char.isdigit():
                self.advance()
            value = self.text[start_pos:self.pos]
            return Token(TokenType.NUMBER, value, start_line, start_col)
        
        # Quoted atoms
        if self.current_char == "'":
            self.advance()
            start_pos = self.pos
            start_line = self.line
            start_col = self.col
            while self.current_char and self.current_char != "'":
                self.advance()
            value = self.text[start_pos:self.pos]
            self.advance()  # skip closing quote
            return Token(TokenType.ATOM, value, start_line, start_col)
        
        # Single character tokens
        token_map = {
            '(': TokenType.LPAREN,
            ')': TokenType.RPAREN,
            '[': TokenType.LBRACKET,
            ']': TokenType.RBRACKET,
            '|': TokenType.PIPE,
            ',': TokenType.COMMA,
            '.': TokenType.PERIOD,
            ':': TokenType.COLON,
            ';': TokenType.SEMICOLON,
        }
        
        if self.current_char in token_map:
            token = Token(token_map[self.current_char], self.current_char, self.line, self.col)
            self.advance()
            return token
        
        # Dash (for -)
        if self.current_char == '-':
            token = Token(TokenType.DASH, '-', self.line, self.col)
            self.advance()
            return token
        
        raise SyntaxError(f"Unknown character: {self.current_char} at line {self.line}, col {self.col}")
    
    def get_all_tokens(self) -> List[Token]:
        tokens = []
        while True:
            token = self.get_next_token()
            tokens.append(token)
            if token.type == TokenType.EOF:
                break
        return tokens


class Parser:
    """Parser for Prolog syntax"""
    
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
    
    def current_token(self) -> Token:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None
    
    def eat(self, token_type: TokenType):
        if self.current_token().type == token_type:
            self.pos += 1
        else:
            raise SyntaxError(f"Expected {token_type}, got {self.current_token().type}")
    
    def parse_term(self) -> Term:
        """Parse term: atom | variable | compound | list"""
        token = self.current_token()
        
        if token.type == TokenType.VARIABLE:
            self.eat(TokenType.VARIABLE)
            return Variable(token.value)
        
        if token.type == TokenType.NUMBER:
            self.eat(TokenType.NUMBER)
            return Atom(token.value)
        
        if token.type == TokenType.LBRACKET:
            return self.parse_list()
        
        if token.type == TokenType.ATOM:
            functor = token.value
            self.eat(TokenType.ATOM)
            
            # Check if it's a compound term
            if self.current_token() and self.current_token().type == TokenType.LPAREN:
                self.eat(TokenType.LPAREN)
                args = []
                while True:
                    args.append(self.parse_term())
                    if self.current_token().type == TokenType.RPAREN:
                        break
                    self.eat(TokenType.COMMA)
                self.eat(TokenType.RPAREN)
                return Compound(functor, args)
            
            return Atom(functor)
        
        raise SyntaxError(f"Unexpected token: {token}")
    
    def parse_list(self) -> ListTerm:
        """Parse list: [] | [Term] | [Term, ...] | [Head|Tail]"""
        self.eat(TokenType.LBRACKET)
        
        # Empty list
        if self.current_token().type == TokenType.RBRACKET:
            self.eat(TokenType.RBRACKET)
            return ListTerm([])
        
        # Parse first element
        first = self.parse_term()
        
        # Check for | (list constructor)
        if self.current_token().type == TokenType.PIPE:
            self.eat(TokenType.PIPE)
            tail = self.parse_term()
            self.eat(TokenType.RBRACKET)
            return ListTerm(head=first, tail=tail)
        
        # Parse remaining elements
        elements = [first]
        while self.current_token().type == TokenType.COMMA:
            self.eat(TokenType.COMMA)
            elements.append(self.parse_term())
        
        self.eat(TokenType.RBRACKET)
        return ListTerm(elements=elements)
    
    def parse_query(self) -> List[Compound]:
        """Parse query: term, term, ..."""
        goals = []
        while True:
            term = self.parse_term()
            if not isinstance(term, Compound):
                raise SyntaxError("Query goal must be a compound term")
            goals.append(term)
            if self.current_token().type != TokenType.COMMA:
                break
            self.eat(TokenType.COMMA)
        return goals
    
    def parse_clause(self) -> Clause:
        """Parse clause: head :- body. or head."""
        head = self.parse_term()
        
        if not isinstance(head, Compound):
            raise SyntaxError("Head must be a compound term")
        
        # Fact
        if self.current_token().type == TokenType.PERIOD:
            self.eat(TokenType.PERIOD)
            return Clause(head)
        
        # Rule
        if self.current_token().type == TokenType.COLON:
            self.eat(TokenType.COLON)
            if self.current_token().type == TokenType.DASH:
                self.eat(TokenType.DASH)
            body = self.parse_query()
            self.eat(TokenType.PERIOD)
            return Clause(head, body)
        
        raise SyntaxError(f"Expected . or :- after head, got {self.current_token()}")


# =========================================================
# 3. SUBSTITUTION AND UNIFICATION
# =========================================================

class Substitution:
    """Substitution mapping variables to terms"""
    
    def __init__(self, mapping: Dict[Variable, Term] = None):
        self.mapping = mapping or {}
    
    def add(self, var: Variable, term: Term):
        self.mapping[var] = term
    
    def apply(self, term: Term) -> Term:
        """Apply substitution to term"""
        if isinstance(term, Variable):
            if term in self.mapping:
                return self.apply(self.mapping[term])
            return term
        if isinstance(term, Compound):
            new_args = [self.apply(arg) for arg in term.args]
            return Compound(term.functor, new_args)
        if isinstance(term, ListTerm):
            new_head = self.apply(term.head) if term.head else None
            new_tail = self.apply(term.tail) if term.tail else None
            return ListTerm(head=new_head, tail=new_tail)
        return term
    
    def compose(self, other: 'Substitution') -> 'Substitution':
        """Compose two substitutions: self after other"""
        new_mapping = {}
        for var, term in self.mapping.items():
            new_mapping[var] = other.apply(term)
        for var, term in other.mapping.items():
            if var not in new_mapping:
                new_mapping[var] = term
        return Substitution(new_mapping)
    
    def __str__(self) -> str:
        if not self.mapping:
            return '{}'
        return '{' + ', '.join(f"{k.name}={v}" for k, v in self.mapping.items()) + '}'
    
    def __repr__(self) -> str:
        return str(self)


def unify(t1: Term, t2: Term, subst: Substitution = None) -> Optional[Substitution]:
    """
    Unify two terms.
    Returns a substitution if they unify, None otherwise.
    """
    if subst is None:
        subst = Substitution()
    
    t1 = subst.apply(t1)
    t2 = subst.apply(t2)
    
    # Both are variables
    if isinstance(t1, Variable) and isinstance(t2, Variable):
        if t1.name == t2.name:
            return subst
        new_subst = Substitution(subst.mapping.copy())
        new_subst.add(t1, t2)
        return new_subst
    
    # t1 is variable
    if isinstance(t1, Variable):
        if occurs_check(t1, t2):
            return None
        new_subst = Substitution(subst.mapping.copy())
        new_subst.add(t1, t2)
        return new_subst
    
    # t2 is variable
    if isinstance(t2, Variable):
        if occurs_check(t2, t1):
            return None
        new_subst = Substitution(subst.mapping.copy())
        new_subst.add(t2, t1)
        return new_subst
    
    # Both are atoms
    if isinstance(t1, Atom) and isinstance(t2, Atom):
        if t1.name == t2.name:
            return subst
        return None
    
    # Both are lists
    if isinstance(t1, ListTerm) and isinstance(t2, ListTerm):
        # Check head
        if t1.head is None and t2.head is None:
            return unify(t1.tail, t2.tail, subst)
        if t1.head is None or t2.head is None:
            return None
        subst = unify(t1.head, t2.head, subst)
        if subst is None:
            return None
        t1_tail = subst.apply(t1.tail)
        t2_tail = subst.apply(t2.tail)
        return unify(t1_tail, t2_tail, subst)
    
    # Both are compounds
    if isinstance(t1, Compound) and isinstance(t2, Compound):
        if t1.functor != t2.functor or len(t1.args) != len(t2.args):
            return None
        for a1, a2 in zip(t1.args, t2.args):
            subst = unify(a1, a2, subst)
            if subst is None:
                return None
        return subst
    
    return None


def occurs_check(var: Variable, term: Term) -> bool:
    """Check if variable occurs in term (to prevent infinite recursion)"""
    if isinstance(term, Variable):
        return var.name == term.name
    if isinstance(term, Compound):
        for arg in term.args:
            if occurs_check(var, arg):
                return True
    if isinstance(term, ListTerm):
        if term.head and occurs_check(var, term.head):
            return True
        if term.tail and occurs_check(var, term.tail):
            return True
    return False


# =========================================================
# 4. KNOWLEDGE BASE
# =========================================================

class KnowledgeBase:
    """Collection of clauses (facts and rules)"""
    
    def __init__(self):
        self.clauses: List[Clause] = []
    
    def add_clause(self, clause: Clause):
        self.clauses.append(clause)
    
    def load_file(self, filename: str):
        """Load Prolog file"""
        with open(filename, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Remove comments
        content = re.sub(r'%.*$', '', content, flags=re.MULTILINE)
        
        # Parse clauses
        lexer = Lexer(content)
        tokens = lexer.get_all_tokens()
        parser = Parser(tokens)
        
        while parser.current_token().type != TokenType.EOF:
            try:
                clause = parser.parse_clause()
                self.add_clause(clause)
            except Exception as e:
                print(f"Parse error: {e}")
                break
    
    def find_clauses(self, goal: Compound) -> List[Tuple[Clause, Substitution]]:
        """Find clauses that could unify with goal"""
        matching = []
        for clause in self.clauses:
            subst = unify(goal, clause.head)
            if subst is not None:
                matching.append((clause, subst))
        return matching
    
    def __str__(self) -> str:
        return '\n'.join(clause.to_string() for clause in self.clauses)


# =========================================================
# 5. BUILT-IN PREDICATES (Level 2)
# =========================================================

class Builtins:
    """Built-in predicates"""
    
    @staticmethod
    def is_builtin(goal: Compound) -> bool:
        return goal.functor in ['=', '\\=', 'member', 'append', 'length', 'is', '<', '>', '=<', '>=', '=:=']
    
    @staticmethod
    def evaluate(goal: Compound, subst: Substitution) -> Generator[Substitution, None, None]:
        """Evaluate built-in predicate, yield substitutions"""
        if goal.functor == '=':
            # Unification: X = Y
            if len(goal.args) == 2:
                result = unify(goal.args[0], goal.args[1], subst)
                if result is not None:
                    yield result
        elif goal.functor == '\\=':
            # Not unifiable: X \= Y
            if len(goal.args) == 2:
                result = unify(goal.args[0], goal.args[1], subst)
                if result is None:
                    yield subst
        elif goal.functor == 'member':
            # member(Element, List)
            if len(goal.args) == 2:
                element = goal.args[0]
                lst = goal.args[1]
                if isinstance(lst, ListTerm):
                    for elem in lst.elements:
                        result = unify(element, elem, subst)
                        if result is not None:
                            yield result
        elif goal.functor == 'append':
            # append(List1, List2, Result)
            if len(goal.args) == 3:
                list1 = goal.args[0]
                list2 = goal.args[1]
                result = goal.args[2]
                if isinstance(list1, ListTerm) and isinstance(list2, ListTerm):
                    combined = ListTerm(elements=list1.elements + list2.elements)
                    unif = unify(result, combined, subst)
                    if unif is not None:
                        yield unif
        elif goal.functor == 'length':
            # length(List, N)
            if len(goal.args) == 2:
                lst = goal.args[0]
                n = goal.args[1]
                if isinstance(lst, ListTerm):
                    length = len(lst.elements)
                    if isinstance(n, Atom) and n.name.isdigit():
                        if int(n.name) == length:
                            yield subst
                    elif isinstance(n, Variable):
                        new_subst = Substitution(subst.mapping.copy())
                        new_subst.add(n, Atom(str(length)))
                        yield new_subst
        elif goal.functor == 'is':
            # X is Expression
            if len(goal.args) == 2:
                result = goal.args[0]
                expr = goal.args[1]
                value = Builtins.eval_arithmetic(expr, subst)
                if value is not None:
                    unif = unify(result, Atom(str(int(value)) if value == int(value) else str(value)), subst)
                    if unif is not None:
                        yield unif
        elif goal.functor in ['<', '>', '=<', '>=', '=:=']:
            # Arithmetic comparisons
            if len(goal.args) == 2:
                left = Builtins.eval_arithmetic(goal.args[0], subst)
                right = Builtins.eval_arithmetic(goal.args[1], subst)
                if left is not None and right is not None:
                    op = goal.functor
                    if op == '<' and left < right:
                        yield subst
                    elif op == '>' and left > right:
                        yield subst
                    elif op == '=<' and left <= right:
                        yield subst
                    elif op == '>=' and left >= right:
                        yield subst
                    elif op == '=:=' and left == right:
                        yield subst
    
    @staticmethod
    def eval_arithmetic(term: Term, subst: Substitution) -> Optional[float]:
        """Evaluate arithmetic expression"""
        term = subst.apply(term)
        
        if isinstance(term, Atom):
            try:
                return float(term.name)
            except ValueError:
                return None
        if isinstance(term, Variable):
            return None
        if isinstance(term, Compound):
            if term.functor == '+':
                left = Builtins.eval_arithmetic(term.args[0], subst)
                right = Builtins.eval_arithmetic(term.args[1], subst)
                return left + right if left is not None and right is not None else None
            if term.functor == '-':
                left = Builtins.eval_arithmetic(term.args[0], subst)
                right = Builtins.eval_arithmetic(term.args[1], subst)
                return left - right if left is not None and right is not None else None
            if term.functor == '*':
                left = Builtins.eval_arithmetic(term.args[0], subst)
                right = Builtins.eval_arithmetic(term.args[1], subst)
                return left * right if left is not None and right is not None else None
            if term.functor == '/':
                left = Builtins.eval_arithmetic(term.args[0], subst)
                right = Builtins.eval_arithmetic(term.args[1], subst)
                return left / right if left is not None and right is not None else None
        return None


# =========================================================
# 6. SLD RESOLUTION (Solver)
# =========================================================

class Solver:
    """SLD resolution engine with backtracking"""
    
    def __init__(self, kb: KnowledgeBase, trace: bool = False):
        self.kb = kb
        self.trace = trace
        self.unification_count = 0
    
    def reset_stats(self):
        self.unification_count = 0
    
    def solve(self, goals: List[Compound]) -> Generator[Substitution, None, None]:
        """Solve query, yield solutions one by one"""
        self.reset_stats()
        initial_subst = Substitution()
        
        # Use stack for DFS with backtracking
        stack = [(goals, initial_subst)]
        
        while stack:
            current_goals, subst = stack.pop()
            
            if self.trace:
                print(f"Goals: {[g.to_string() for g in current_goals]}, Subst: {subst}")
            
            if not current_goals:
                yield subst
                continue
            
            # Select first goal
            goal = current_goals[0]
            remaining_goals = current_goals[1:]
            
            # Check if built-in
            if Builtins.is_builtin(goal):
                for new_subst in Builtins.evaluate(goal, subst):
                    self.unification_count += 1
                    stack.append((remaining_goals, new_subst))
                continue
            
            # Find matching clauses
            for clause, clause_subst in self.kb.find_clauses(goal):
                self.unification_count += 1
                
                # Apply clause substitution
                new_subst = subst.compose(clause_subst)
                
                # Get body goals
                body_goals = [new_subst.apply(g) for g in clause.body]
                
                # New goal list: body_goals + remaining_goals
                new_goals = body_goals + remaining_goals
                
                stack.append((new_goals, new_subst))
    
    def solve_query(self, query_str: str) -> Generator[Dict[Variable, Term], None, None]:
        """Parse and solve query"""
        # Remove trailing period if present
        query_str = query_str.rstrip('.')
        
        lexer = Lexer(query_str)
        tokens = lexer.get_all_tokens()
        parser = Parser(tokens)
        goals = parser.parse_query()
        
        for subst in self.solve(goals):
            # Extract variable bindings
            result = {}
            for var, term in subst.mapping.items():
                result[var] = term
            yield result
    
    def print_solutions(self, query_str: str):
        """Print all solutions for query"""
        print(f"Query: {query_str}")
        print("-" * 40)
        
        solutions = list(self.solve_query(query_str))
        
        if not solutions:
            print("false.")
        else:
            for i, sol in enumerate(solutions, 1):
                if not sol:
                    print(f"{i}. true.")
                else:
                    bindings = ', '.join(f"{k.name} = {v}" for k, v in sol.items())
                    print(f"{i}. {bindings}")
            print(f"{len(solutions)} solution(s) found.")
        
        print(f"Unifications performed: {self.unification_count}")


# =========================================================
# 7. REPL (Read-Eval-Print Loop)
# =========================================================

class REPL:
    """Interactive Prolog interpreter"""
    
    def __init__(self):
        self.kb = KnowledgeBase()
        self.solver = Solver(self.kb, trace=False)
        self.loaded_files = []
    
    def load_file(self, filename: str):
        """Load Prolog file into knowledge base"""
        try:
            self.kb.load_file(filename)
            self.loaded_files.append(filename)
            print(f"Loaded: {filename}")
        except Exception as e:
            print(f"Error loading {filename}: {e}")
    
    def consult(self, filename: str):
        """Alias for load_file"""
        self.load_file(filename)
    
    def query(self, query_str: str):
        """Execute query"""
        self.solver.print_solutions(query_str)
    
    def set_trace(self, enabled: bool):
        """Enable/disable trace mode"""
        self.solver.trace = enabled
        print(f"Trace mode: {'ON' if enabled else 'OFF'}")
    
    def list_kb(self):
        """List all clauses in knowledge base"""
        print(str(self.kb))
    
    def run(self):
        """Start REPL"""
        print("=" * 50)
        print("Prolog Interpreter")
        print("Levels 1-2 (Basic + Lists + Arithmetic + Builtins)")
        print("=" * 50)
        print("Commands:")
        print("  query.               - execute query (without ?- prefix)")
        print("  consult('file.pl')   - load file")
        print("  listing              - show KB")
        print("  trace                - enable trace mode")
        print("  notrace              - disable trace mode")
        print("  quit                 - exit")
        print("=" * 50)
        
        while True:
            try:
                user_input = input("?- ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'halt']:
                    print("Goodbye!")
                    break
                
                if user_input == '':
                    continue
                
                if user_input.startswith('consult'):
                    match = re.search(r"'([^']+)'", user_input)
                    if match:
                        self.consult(match.group(1))
                    continue
                
                if user_input == 'listing':
                    self.list_kb()
                    continue
                
                if user_input == 'trace':
                    self.set_trace(True)
                    continue
                
                if user_input == 'notrace':
                    self.set_trace(False)
                    continue
                
                # Execute query
                self.query(user_input)
                    
            except KeyboardInterrupt:
                print("\nInterrupted")
            except EOFError:
                print("\nGoodbye!")
                break
            except Exception as e:
                print(f"Error: {e}")


# =========================================================
# 8. MAIN
# =========================================================

def main():
    """Main entry point"""
    import sys
    
    repl = REPL()
    
    if len(sys.argv) > 1:
        for filename in sys.argv[1:]:
            repl.load_file(filename)
    
    repl.run()


if __name__ == "__main__":
    main()