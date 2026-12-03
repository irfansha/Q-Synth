#!/usr/bin/env sh

Path_to_benchmarks="../../Benchmarks/SAT-24/Standard/"
Root="../../"
Python_file="QSynth-venv/bin/python"

declare -a Platforms=(
    "tenerife"
    "melbourne"
)

declare -a Subarch=(
    ""
    "-sub"
)

declare -a Instances=(
    "or.qasm"
    "adder.qasm"
    "barenco_tof_4.qasm"
)

for platform in "${Platforms[@]}"; do

  echo -e "\n\nPlatform: "${platform}
  echo "============================"
  for file in ${Instances[@]}; do

      echo -e "Circuit: "$file
      echo "========"

      for sb in "${Subarch[@]}"; do

          echo "Using subarchitectues: "$sb
          echo "======"


          echo "SAT:"
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric cx-count -m sat $sb
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric cx-depth -m sat $sb
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric depth -m sat $sb
          echo "===="

          echo "PLANNING:"
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric cx-count -m global $sb
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric cx-depth -m cost_opt $sb
          echo "===="
          "$Root$Python_file" "$Root/q-synth.py" layout -na -1 -v0 -p $platform $Path_to_benchmarks$file --metric depth -m cost_opt $sb
          echo "===="
      done

  done
done
