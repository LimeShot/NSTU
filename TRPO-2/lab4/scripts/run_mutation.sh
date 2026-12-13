#!/bin/bash
# Мутационное тестирование: в MergeSort.kt вносятся дефекты,
# тесты перезапускаются, фиксируется число обнаруживших их тестов.
set -u
export PATH=$HOME/.local/bin:$PATH
LAB4=$(cd "$(dirname "$0")/.." && pwd)
SRC=$LAB4/../lab2/src/MergeSort.kt
JUNIT=/tmp/junit-console.jar
STDLIB=$HOME/.local/opt/kotlinc/lib/kotlin-stdlib.jar

run_tests() { # $1 - файл MergeSort.kt, $2 - метка
    local out=/tmp/lab4-mut
    rm -rf $out
    kotlinc "$1" "$LAB4/tests/MergeSortTest.kt" -cp $JUNIT -d $out 2>/dev/null
    echo "=== $2 ==="
    java -jar $JUNIT execute -cp "$out:$STDLIB" --scan-classpath --details=summary 2>&1 |
        grep -E "tests (successful|failed)"
    java -jar $JUNIT execute -cp "$out:$STDLIB" --scan-classpath --details=flat 2>&1 |
        grep -B0 "✘" | sed 's/^.*✘/  ПРОВАЛЕН:/' | head -30
    echo
}

run_tests "$SRC" "Исходный код (без дефектов)"

# Дефект 1: < заменено на <= в слиянии — нарушение устойчивости
sed 's/if (cmp(src\[j\], src\[i\]) < 0)/if (cmp(src[j], src[i]) <= 0)/' "$SRC" > /tmp/MergeSortM1.kt
run_tests /tmp/MergeSortM1.kt "Дефект 1: '<' -> '<=' при слиянии (нарушение устойчивости)"

# Дефект 2: ширина блока утраивается вместо удвоения
sed 's/width \*= 2/width *= 3/' "$SRC" > /tmp/MergeSortM2.kt
run_tests /tmp/MergeSortM2.kt "Дефект 2: 'width *= 2' -> 'width *= 3' (пропуск слияний)"

# Дефект 3: хвост левого блока копируется не полностью
sed 's/while (i < mid) dst\[k++\] = src\[i++\]/while (i < mid - 1) dst[k++] = src[i++]/' "$SRC" > /tmp/MergeSortM3.kt
run_tests /tmp/MergeSortM3.kt "Дефект 3: 'i < mid' -> 'i < mid - 1' (потеря хвоста блока)"
