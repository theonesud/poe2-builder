---
trigger: always_on
description: When coding with backend
---

GOAL: TO WRITE CLEAN, STABLE CODE

- Always fix packages to their stable versions. Never use >= or ^.
- Always keep imports at the top of the file.
- Use pre-built functions from known libraries or existing codebase.
- Write the most optimized code with the minimal amount of readable words to achieve the desired functionality. Minimize the number of if else conditions and loops.
- Create the minimum number of variables, functions, classes. Never create a function or a variable if it is going to be used only once; Do that functionality inline. 
- Fail loudly instead of creating a fallback based on assumptions.
- Never add comments in your code. 
- Never add try excepts in safe areas.

FYI: The backend env is in backend/.venv (managed by uv) and frontend's env (managed by bun) is in frontend/node_modules
Run ./format.sh (present in the frontend and backend folders) to format and lint your changes in the respective folders. Dont run ruff or biome separately.
Do not run tests until I ask you.