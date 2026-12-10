#pragma once
#include <array>
#include <cstdint>
#include <vector>
#include <tuple>
namespace demoncore::living {
// Verified against pinned world baseline, never a scheduler or spawn contract.
struct AssaultAnchor {std::uint32_t quest,zone,variable,scenario;};
inline constexpr std::array<AssaultAnchor,4> AssaultAnchors{{
    {45838,7334,13002,1705},{45840,7503,13003,1706},
    {45839,7541,13005,1707},{45812,7558,13004,1704}
}};
inline constexpr char NativeAssaultSelect[]=
    "SELECT q.QuestID,q.QuestInfoID,q.QuestSortID,q.StartTime,q.ResetTime,q.VariableID,q.Value "
    "FROM (SELECT 1) seed LEFT JOIN (SELECT QuestID,QuestInfoID,QuestSortID,StartTime,ResetTime,VariableID,Value "
    "FROM world_quest WHERE QuestInfoID=146 OR QuestID IN (45838,45840,45839,45812) ORDER BY QuestID LIMIT 5) q ON 1=1";
struct NativeAssaultRow {
    std::uint32_t quest=0,info=0,zone=0,start=0,reset=0,variable=0,value=0;
};
enum class AssaultObservationState {Unknown, NoCurrentPersistedWrapper, PersistedWrapper};
struct AssaultObservation {
    AssaultObservationState state=AssaultObservationState::Unknown;
    std::uint32_t quest=0,zone=0,start=0,reset=0;
    auto key()const{return std::tie(state,quest,zone,start,reset);}
    bool operator==(const AssaultObservation& other)const{return key()==other.key();}
};
// Native persistence may lag live state. No completion, reward or authority
// can be inferred from disappearance, expiry, or a successful read.
inline AssaultObservation observeAssaults(const std::vector<NativeAssaultRow>& rows,std::uint64_t now){
    if(!now||rows.size()>AssaultAnchors.size())return {};
    AssaultObservation current{AssaultObservationState::NoCurrentPersistedWrapper,0,0,0,0};
    std::array<bool,4> seen{};
    for(const auto& r:rows){
        std::size_t i=0;
        while(i<AssaultAnchors.size()&&AssaultAnchors[i].quest!=r.quest)++i;
        if(i==AssaultAnchors.size()||seen[i]||r.info!=146||r.zone!=AssaultAnchors[i].zone||!r.start||r.reset<=r.start||r.start>now||
            r.variable!=AssaultAnchors[i].variable||r.value!=1)return {};
        seen[i]=true;
        if(r.reset<=now)continue;
        if(current.state==AssaultObservationState::PersistedWrapper)return {}; // conflicting native wrappers
        current={AssaultObservationState::PersistedWrapper,r.quest,AssaultAnchors[i].zone,r.start,r.reset};
    }
    return current;
}
class NativeAssaultObservation {
public:
    bool accept(AssaultObservation next){
        if(known_&&last_==next)return false;
        known_=true;last_=next;return true;
    }
    void reset(){known_=false;last_={};}
    const AssaultObservation& last()const{return last_;}
private:
    bool known_=false;
    AssaultObservation last_{};
};
}
