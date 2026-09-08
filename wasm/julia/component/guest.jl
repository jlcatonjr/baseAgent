# DGA augmented-agent `step` — LINEAR-MEMORY Component-Model guest core (Julia, external-LLVM path).
# Eight $root scalar imports + one `step` export. The host computes the model policy once per step and
# exposes its decomposed parts as scalar getters (ask-code=opcode byte, ask-arg1/arg2=integer args);
# the guest is the generic confined actuator (identical dispatch to wasm/julia/guest.jl, no byte parse).
@inline here_x() = Base.llvmcall(("""declare i32 @i_here_x() #1
  define i32 @e() #0 { %r=call i32 @i_here_x() ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="here-x"}""","e"), Int32, Tuple{})
@inline here_y() = Base.llvmcall(("""declare i32 @i_here_y() #1
  define i32 @e() #0 { %r=call i32 @i_here_y() ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="here-y"}""","e"), Int32, Tuple{})
@inline ask_code() = Base.llvmcall(("""declare i32 @i_ask_code() #1
  define i32 @e() #0 { %r=call i32 @i_ask_code() ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-code"}""","e"), Int32, Tuple{})
@inline ask_arg1() = Base.llvmcall(("""declare i32 @i_ask_arg1() #1
  define i32 @e() #0 { %r=call i32 @i_ask_arg1() ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-arg1"}""","e"), Int32, Tuple{})
@inline ask_arg2() = Base.llvmcall(("""declare i32 @i_ask_arg2() #1
  define i32 @e() #0 { %r=call i32 @i_ask_arg2() ret i32 %r }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="ask-arg2"}""","e"), Int32, Tuple{})
@inline move_to(x::Int32,y::Int32) = Base.llvmcall(("""declare void @i_move_to(i32,i32) #1
  define void @e(i32 %x,i32 %y) #0 { call void @i_move_to(i32 %x,i32 %y) ret void }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="move-to"}""","e"), Cvoid, Tuple{Int32,Int32}, x, y)
@inline post_bid(p::Float64) = Base.llvmcall(("""declare void @i_post_bid(double) #1
  define void @e(double %p) #0 { call void @i_post_bid(double %p) ret void }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="post-bid"}""","e"), Cvoid, Tuple{Float64}, p)
@inline post_ask(p::Float64) = Base.llvmcall(("""declare void @i_post_ask(double) #1
  define void @e(double %p) #0 { call void @i_post_ask(double %p) ret void }
  attributes #0={alwaysinline}
  attributes #1={"wasm-import-module"="\$root" "wasm-import-name"="post-ask"}""","e"), Cvoid, Tuple{Float64}, p)

# generic confined actuator: locale read (POLA), then dispatch on the host-mediated opcode.
function step()::Int32
  hx = here_x(); hy = here_y()          # POLA locale read (parity with wasm/julia/guest.jl)
  c = ask_code()
  if c == Int32(109)                    # 'm' move
    move_to(ask_arg1(), ask_arg2()); return Int32(1)
  elseif c == Int32(98)                 # 'b' bid  (arg1 = price)
    post_bid(Float64(ask_arg1())); return Int32(1)
  elseif c == Int32(97)                 # 'a' ask
    post_ask(Float64(ask_arg1())); return Int32(1)
  elseif c == Int32(100)                # 'd' die
    return Int32(0)
  else                                  # 's' / unknown -> stay (fail-closed)
    return Int32(1)
  end
end

import InteractiveUtils
InteractiveUtils.code_llvm(stdout, step, (); debuginfo=:none, raw=false, dump_module=true)
