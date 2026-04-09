parent(james, harry).
parent(lily, harry).
parent(harry, james_jr).
parent(ginny, james_jr).
parent(arthur, ron).
parent(molly, ron).
parent(arthur, ginny).
parent(molly, ginny).

male(james).
male(harry).
male(james_jr).
male(arthur).
male(ron).

female(lily).
female(ginny).
female(molly).

father(X, Y) :- parent(X, Y), male(X).
mother(X, Y) :- parent(X, Y), female(X).
grandparent(X, Z) :- parent(X, Y), parent(Y, Z).
ancestor(X, Z) :- parent(X, Z).
ancestor(X, Z) :- parent(X, Y), ancestor(Y, Z).