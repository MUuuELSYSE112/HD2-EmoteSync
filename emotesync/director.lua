-- SPDX-License-Identifier: MPL-2.0
-- Numeric shot evaluator for HD2. No filesystem access, audio calls or hotkeys.
-- @settings
local E = stingray
local U, W, C = E.Unit, E.World, E.Camera
local V, Q, M = E.Vector3, E.Quaternion, E.Matrix4x4
local sin, cos, sqrt = math.sin, math.cos, math.sqrt
local avatarPath = "content/fac_helldivers/cha_avatar/avatar_helldiver"
local active, view, anchor, actor, previous
local nextCheck, elapsed = 0, 0

-- Poses are ordinary Lua numbers. Engine-side vector temporaries never cross frames.
local function components(v) return {V.to_elements(v)} end
local function vector(a) return V(a[1], a[2], a[3]) end
local function add(a,b)
    return {a[1]+b[1],a[2]+b[2],a[3]+b[3]}
end
local function sub(a,b)
    return {a[1]-b[1],a[2]-b[2],a[3]-b[3]}
end
local function close(a,b,d)
    return math.abs(a[1]-b[1])<d and math.abs(a[2]-b[2])<d and math.abs(a[3]-b[3])<d
end
local function mul(a,b)
    local i,j,k,w = unpack(a)
    local x,y,z,s = unpack(b)
    return {w*x+s*i+j*z-k*y,w*y+s*j+k*x-i*z,w*z+s*k+i*y-j*x,w*s-i*x-j*y-k*z}
end
local function inverse(q)
    return {-q[1],-q[2],-q[3],q[4]}
end
local function rotate(q,p)
    return mul(mul(q,{p[1],p[2],p[3],0}),inverse(q))
end
local function nativeRotation(q)
    local x,y,z,s = unpack(q)
    local r=sqrt(x*x+y*y+z*z)
    if r<1e-7 then return Q.axis_angle(V(0,0,1),0) end
    return Q.axis_angle(V(x/r,y/r,z/r),2*math.atan2(r,s))
end
local function axisZ(a) return {0,0,sin(a*.5),cos(a*.5)} end
local function rotNear(a,b)
    return math.abs(a[1]*b[1]+a[2]*b[2]+a[3]*b[3]+a[4]*b[4])>.99999
end
local function localPose(unit,n)
    return components(U.local_position(unit,n)), {Q.to_elements(U.local_rotation(unit,n))}
end
local function absolute(unit,n)
    return components(U.world_position(unit,n)), {Q.to_elements(U.world_rotation(unit,n))}
end
local function write(v,p,q)
    U.set_local_position(v.u,v.node,vector(p))
    U.set_local_rotation(v.u,v.node,nativeRotation(q))
    W.update_unit(v.world,v.u)
end

local function world()
    if E.Application.main_world then return E.Application.main_world() end
    local list=E.Application.worlds()
    if #list==1 then return list[1] end
end
local function usable(u)
    return u and U.alive(u) and U.has_animation_state_machine(u)
end
local function performer(w)
    local list=W.units_by_resource(w,avatarPath)
    if type(list)~="table" then return end
    if #list==1 and usable(list[1]) then return list[1] end
    -- With multiple actors, follow only the locally owned avatar resolved by the game.
    local N,G,S=E.Network,E.GameSession,E.UnitSynchronizer
    if not (N and G and S and #list>1) then return end
    local session=N.game_session()
    if not session or session==0 or not G.in_session(session) then return end
    local peer=N.peer_id()
    local sync=G.unit_synchronizer(session)
    if not sync or sync==0 or not peer then return end
    for _,id in pairs(G.objects_owned_by(session,peer)) do
        if G.game_object_exists(session,id) and G.game_object_is_type(session,id,"un6y1d")
            and G.game_object_owner(session,id)==peer then
            local a=G.game_object_field(session,id,"fZtqDaaa")
            if type(a)~="number" or a<0 or a>=32767 or not G.game_object_exists(session,a) then return end
            if not (G.game_object_is_type(session,a,"gl7xl2w") or G.game_object_is_type(session,a,"Gv1GRtER")) then return end
            if G.game_object_owner(session,a)~=peer or (G.game_object_field(session,a,"health") or 0)<=0 then return end
            local u=S.game_object_id_to_unit(sync,a)
            for _,candidate in ipairs(list) do
                if candidate==u and usable(u) and S.unit_to_game_object_id(sync,u)==a then return u end
            end
        end
    end
end

local function stillPresent(v)
    if not v or world()~=v.world or not U.alive(v.u) then return false end
    if U.num_cameras(v.u)~=1 or U.num_scene_graph_items(v.u)~=v.nodes then return false end
    v.camera=U.camera(v.u,1)
    return v.camera and C.node(v.camera)==v.node
end

local function acquire(w)
    local rendered=W.debug_camera_pose(w)
    if not rendered then return end
    local eye=components(M.translation(rendered))
    local forward=components(M.y(rendered))
    local match
    for _,candidate in ipairs(W.units(w)) do
        if candidate~=actor and U.alive(candidate) and U.num_cameras(candidate)==1 then
            local camera=U.camera(candidate,1)
            local n=C.node(camera)
            local nodes=U.num_scene_graph_items(candidate)
            if n and n>=1 and n<=nodes then
                local transform=C.world_pose(camera,candidate)
                local wp,wq=absolute(candidate,n)
                if close(eye,components(M.translation(transform)),.025)
                    and close(forward,components(M.y(transform)),.01)
                    and close(eye,wp,.025) and close(forward,rotate(wq,{0,1,0}),.01) then
                    if match then return end
                    local p,q=localPose(candidate,n)
                    match={u=candidate,node=n,nodes=nodes,world=w,camera=camera,
                           home=p,rotation=q,fov=C.vertical_fov(camera)}
                end
            end
        end
    end
    return match
end

local function release()
    local v=view
    active,view,anchor,previous=nil,nil,nil,nil
    if not v then return end
    pcall(function()
        if not stillPresent(v) then return end
        local p,q=localPose(v.u,v.node)
        if v.last and close(v.last,p,.015) and rotNear(v.lastQ,q) then
            write(v,v.home,v.rotation)
        end
        if v.lastFov and math.abs(C.vertical_fov(v.camera)-v.lastFov)<.002 then
            C.set_vertical_fov(v.camera,v.fov)
        end
    end)
end

local function sample(t)
    local lo,hi=1,#SHOTS
    while lo<hi do
        local mid=math.ceil((lo+hi)/2)
        if SHOTS[mid][1]<=t then lo=mid else hi=mid-1 end
    end
    local a,b=SHOTS[lo],SHOTS[lo+1]
    local v={}
    local u=(b and b[9]==0) and (t-a[1])/(b[1]-a[1]) or 0
    for i=2,8 do v[i]=a[i]+u*((b or a)[i]-a[i]) end
    local eye={v[2],v[3],v[4]}
    local dx,dy,dz=unpack(sub({v[5],v[6],v[7]},eye))
    local yaw=math.atan2(-dx,dy)
    local tilt=.5*math.atan2(dz,sqrt(dx*dx+dy*dy))
    return eye,mul(axisZ(yaw),{sin(tilt),0,0,cos(tilt)}),v[8]
end

local function tick(dt)
    elapsed=elapsed+math.min(.25,math.max(0,tonumber(dt) or 0))
    local w=world()
    if not w or w==0 then release();actor=nil;nextCheck=0;return end
    if w~=active and anchor then release();actor=nil;nextCheck=0 end
    if elapsed>=nextCheck then
        local current=performer(w)
        nextCheck=elapsed+.1
        if current~=actor then release();actor=current end
    end
    if not usable(actor) then release();actor=nil;return end
    local t,d=U.animation_layer_info(actor,9)
    if type(t)~="number" or type(d)~="number" or math.abs(d-DURATION)>.01
        or t<0 or t>=DURATION or t~=t or d~=d then release();return end
    if previous and t<previous-.05 then release() end
    if not active then
        if t>.50 then return end
        local p,q=absolute(actor,1)
        local front=rotate(q,{0,1,0})
        anchor={p=p,q=axisZ(math.atan2(-front[1],front[2]))}
        active=w
    end
    previous=t
end

local function draw()
    if not active then return end
    if world()~=active or not usable(actor) then release();return end
    if not view then
        view=acquire(active)
        if not view then return end
    end
    if not stillPresent(view) then release();return end
    local p,q=localPose(view.u,view.node)
    local wp,wq=absolute(view.u,view.node)
    local parent=mul(wq,inverse(q))
    local origin=sub(wp,rotate(parent,p))
    if view.last and (not close(p,view.last,.015) or not rotNear(q,view.lastQ)) then
        view.home,view.rotation=p,q
    end
    local pos,aim,fov=sample(previous)
    local target=add(anchor.p,rotate(anchor.q,pos))
    local localP=rotate(inverse(parent),sub(target,origin))
    local localQ=mul(inverse(parent),mul(anchor.q,aim))
    view.last,view.lastQ,view.lastFov=localP,localQ,fov
    write(view,localP,localQ)
    C.set_vertical_fov(view.camera,fov)
end

local failed=false
local function safely(fn,...)
    if not failed and not pcall(fn,...) then
        release()
        failed=true
    end
end
local function reset()
    release()
    actor=nil
    elapsed,nextCheck,failed=0,0,false
end
if ADDON then
    return {on_enable=reset,on_disable=reset,
            on_update=function(_,dt) safely(tick,dt) end,
            on_render=function() safely(draw) end}
end
function init() reset() end
function update(dt) safely(tick,dt) end
function render() safely(draw) end
function shutdown() reset() end
