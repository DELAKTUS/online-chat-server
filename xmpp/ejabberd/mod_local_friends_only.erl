-module(mod_local_friends_only).
-behaviour(gen_mod).

-export([start/2, stop/1, reload/3, depends/2, mod_options/1, mod_opt_type/1, mod_doc/0]).
-export([filter_packet/1, drop_sent_error/1, filter_offline/1, filter_subscription/2]).

-include_lib("xmpp/include/xmpp.hrl").

start(_Host, Opts) ->
    case gen_mod:get_opt(enabled, Opts) of
        true ->
            {ok, [{hook, user_receive_packet, filter_packet, 30},
                  {hook, user_send_packet, drop_sent_error, 30},
                  {hook, offline_message_hook, filter_offline, 30},
                  {hook, roster_in_subscription, filter_subscription, 30}]};
        false ->
            ok
    end.

stop(_Host) -> ok.
reload(_Host, _NewOpts, _OldOpts) -> ok.
depends(_Host, _Opts) -> [{mod_roster, hard}].
mod_options(_Host) -> [{enabled, true}].
mod_opt_type(enabled) -> econf:bool().
mod_doc() -> #{}.

filter_packet({Pkt, State} = Acc) when is_record(Pkt, message); is_record(Pkt, presence); is_record(Pkt, iq) ->
    case is_local_stranger(xmpp:get_from(Pkt), xmpp:get_to(Pkt)) of
        false -> Acc;
        true ->
            case xmpp:get_type(Pkt) of
                error -> {xmpp:set_els(strip(Pkt), [E || E <- [xmpp:get_error(Pkt)], E /= undefined]), State};
                _ -> refuse(Pkt), {stop, {drop, State}}
            end
    end;
filter_packet(Acc) -> Acc.

drop_sent_error({Pkt, State} = Acc) when is_record(Pkt, message); is_record(Pkt, presence); is_record(Pkt, iq) ->
    case xmpp:get_type(Pkt) == error andalso is_local_stranger(xmpp:get_from(Pkt), xmpp:get_to(Pkt)) of
        true -> {stop, {drop, State}};
        false -> Acc
    end;
drop_sent_error(Acc) -> Acc.

filter_offline({_Action, #message{from = From, to = To} = Msg} = Acc) ->
    case is_local_stranger(From, To) of
        true -> refuse(Msg), {stop, {drop, Msg}};
        false -> Acc
    end.

filter_subscription(_Acc, #presence{from = #jid{luser = U, lserver = S}, to = #jid{lserver = S}})
  when U /= <<>> ->
    {stop, false};
filter_subscription(Acc, _) -> Acc.

strip(#message{} = M) -> M#message{body = [], subject = [], thread = undefined};
strip(#presence{} = P) -> P#presence{status = [], show = undefined};
strip(Pkt) -> Pkt.

is_local_stranger(#jid{luser = U, lserver = S} = From, #jid{luser = ToU, lserver = S} = To)
  when U /= <<>>, U /= ToU ->
    not mod_roster:is_subscribed(From, To);
is_local_stranger(_, _) -> false.

refuse(#message{type = T} = Msg) when T /= error, T /= groupchat, T /= headline ->
    Err = xmpp:err_policy_violation(<<"Messages from strangers are rejected">>, xmpp:get_lang(Msg)),
    ejabberd_router:route_error(Msg, Err);
refuse(#iq{type = T} = IQ) when T == get; T == set ->
    ejabberd_router:route_error(IQ, xmpp:err_service_unavailable());
refuse(_) -> ok.
