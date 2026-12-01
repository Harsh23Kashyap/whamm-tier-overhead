(module
  (memory 1)
  (memory 1)
  (export "memory" (memory 0))
  (export "_start" (func 0))
  (func (local i32)
    i32.const 32
    local.set 0
    local.get 0
    local.get 0
    i32.load 1 offset=28 align=1
    i32.const 1
    i32.add
    i32.store 1 offset=28 align=1
    i32.const 0
    local.get 0
    i32.store
  )
)
