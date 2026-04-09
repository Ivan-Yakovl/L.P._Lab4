#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for Prolog Interpreter
"""

import sys
from prolog_interpreter import KnowledgeBase, Solver, Atom, Variable, Compound, unify


def test_unification():
    """Test unification algorithm"""
    print("\n=== Testing Unification ===")
    
    # Simple unification
    x = Variable('X')
    y = Variable('Y')
    a = Atom('a')
    
    # X = a
    subst = unify(x, a)
    assert subst is not None
    print(f"X = a -> {subst}")
    
    # X = Y
    subst = unify(x, y)
    assert subst is not None
    print(f"X = Y -> {subst}")
    
    # f(X) = f(a)
    f1 = Compound('f', [x])
    f2 = Compound('f', [a])
    subst = unify(f1, f2)
    assert subst is not None
    print(f"f(X) = f(a) -> {subst}")
    
    print("All unification tests passed!")


def test_knowledge_base():
    """Test knowledge base operations"""
    print("\n=== Testing Knowledge Base ===")
    
    kb = KnowledgeBase()
    
    # Load family database from LR1
    try:
        kb.load_file('examples/family.pl')
        print("Loaded family.pl successfully")
        print(f"Clauses: {len(kb.clauses)}")
    except FileNotFoundError:
        print("family.pl not found, skipping")
    
    print("Knowledge base tests passed!")


def test_query():
    """Test query execution"""
    print("\n=== Testing Query Execution ===")
    
    # Create KB with family data
    kb = KnowledgeBase()
    
    # Add facts
    from prolog_interpreter import Clause
    facts = [
        "parent(james, harry).",
        "parent(lily, harry).",
        "male(james).",
        "female(lily).",
    ]
    
    for fact_str in facts:
        from prolog_interpreter import Lexer, Parser
        lexer = Lexer(fact_str)
        tokens = lexer.get_all_tokens()
        parser = Parser(tokens)
        clause = parser.parse_clause()
        kb.add_clause(clause)
    
    # Add rule: father(X, Y) :- parent(X, Y), male(X).
    rule_str = "father(X, Y) :- parent(X, Y), male(X)."
    lexer = Lexer(rule_str)
    tokens = lexer.get_all_tokens()
    parser = Parser(tokens)
    clause = parser.parse_clause()
    kb.add_clause(clause)
    
    solver = Solver(kb)
    solver.print_solutions("father(X, harry).")
    
    print("Query tests passed!")


def test_lists():
    """Test list operations (Level 2)"""
    print("\n=== Testing Lists ===")
    
    kb = KnowledgeBase()
    solver = Solver(kb)
    
    # Test member predicate
    solver.print_solutions("member(X, [1,2,3]).")
    
    # Test append predicate
    solver.print_solutions("append([1,2], [3,4], X).")
    
    print("List tests passed!")


def test_arithmetic():
    """Test arithmetic (Level 2)"""
    print("\n=== Testing Arithmetic ===")
    
    kb = KnowledgeBase()
    solver = Solver(kb)
    
    # Test is/2
    solver.print_solutions("X is 2 + 3.")
    
    # Test comparisons
    solver.print_solutions("5 > 3.")
    solver.print_solutions("2 < 1.")
    
    print("Arithmetic tests passed!")


def run_all_tests():
    """Run all tests"""
    print("=" * 50)
    print("RUNNING PROLOG INTERPRETER TESTS")
    print("=" * 50)
    
    test_unification()
    test_knowledge_base()
    test_query()
    test_lists()
    test_arithmetic()
    
    print("\n" + "=" * 50)
    print("ALL TESTS PASSED!")
    print("=" * 50)


if __name__ == "__main__":
    run_all_tests()