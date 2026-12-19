-- SPDX-License-Identifier: MPL-2.0
-- A synthetic, single-avatar ship. The game normally supplies all these interfaces.
local original={0,-4,1.4}
local rotation={0,0,0,1}
local player={p={1,2,0},q=rotation,ready=true}
local rig={p=original,q=rotation}
local lens={angle=1.2}
local scene={}
local now,duration,reads,writes=0,1,0,0
local function near(a,b) return math.abs(a-b)<1e-5 end
local function element(a) return unpack(a) end
local function forward(pose)
    local x,y,z,w=unpack(pose.q)
    return {-2*w*z+2*x*y,1-2*x*x-2*z*z,2*w*x+2*y*z}
end
local function pos(u) return u.p end
local function rot(u) return u.q end
stingray={
    Vector3=setmetatable({to_elements=element},{__call=function(_,x,y,z) return {x,y,z} end}),
    Quaternion={to_elements=element,axis_angle=function(v,t)
        local s=math.sin(t/2)
        return {v[1]*s,v[2]*s,v[3]*s,math.cos(t/2)}
    end},
    Matrix4x4={translation=pos,y=forward},
    Application={main_world=function() return scene end},
    World={
      units_by_resource=function()return {player} end,
      units=function()return {player,rig}end,
      debug_camera_pose=function()return rig end,
      update_unit=function(w,u)assert(w==scene and u==rig);writes=writes+1 end
    },
    Unit={
      alive=function(u)return u~=nil and not u.dead end,
      has_animation_state_machine=function(u)return u.ready end,
      animation_layer_info=function(u,n)
        assert(u==player and u.ready and n==9)
        reads=reads+1;return now,duration
      end,
      num_cameras=function(u)return u==rig and 1 or 0 end,
      camera=function(u,n)assert(u==rig and n==1);return lens end,
      num_scene_graph_items=function()return 2 end,
      local_position=pos,local_rotation=rot,world_position=pos,world_rotation=rot,
      set_local_position=function(u,n,v)assert(u==rig and n==2);rig.p=v end,
      set_local_rotation=function(u,n,v)assert(u==rig and n==2);rig.q=v end
    },
    Camera={
      node=function()return 2 end,world_pose=function()return rig end,
      vertical_fov=function()return lens.angle end,
      set_vertical_fov=function(_,value)lens.angle=value end
    }
}
function exercise()
    local start=host and host.on_enable or init
    local stop=host and host.on_disable or shutdown
    local function tick(t,d)
        now,duration=t,d
        if host then host.on_update({},1/60);host.on_render({})
        else update(1/60);render() end
    end
    local function home()
        assert(near(lens.angle,1.2) and near(rig.p[2],-4) and near(rig.p[3],1.4))
        assert(near(math.abs(rig.q[4]),1))
    end
    start()
    for j=1,15 do tick(.1,1)end
    assert(writes==0)
    for j=1,3 do
        tick(0,12)
        assert(near(rig.p[2],5.95) and near(lens.angle,math.rad(35)))
        tick(2.999,12)
        assert(near(rig.p[1],-.25))
        tick(3,12)
        assert(near(rig.p[1],1.5) and near(lens.angle,math.rad(31)))
        tick(.015,1.06667)
        home()
    end
    for i=0,719 do tick(i/60,12) end
    tick(12,12);home()
    tick(.03,12)
    player.ready=false
    local n=reads
    tick(.05,12);home()
    assert(reads==n)
    player.ready=true
    for i=1,20 do tick(.01,1)end
    tick(.01,12)
    assert(not near(lens.angle,1.2))
    stop()
    home()
end
