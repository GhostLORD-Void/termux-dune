# DUNE  •  interactive Bash integration
[[ $- == *i* ]] || return 0
__dune_root="$HOME/.config/termux-dune"

__dune_view() {
    command python3 -ISB "$__dune_root/studio.py" "$@"
}

dune-ui() {
    local result
    case ${1-} in
        ''|panel)
            if [[ ! -t 0 || ! -t 2 ]]; then __dune_view help; return; fi
            # fd 3 carries only a selected absolute path and a trailing dot.
            # Preserve spaces, newlines and shell punctuation without eval.
            result=$(__dune_view panel 3>&1 1>&2) || return
            if [[ $result == /*. ]]; then builtin cd -- "${result%.}"; fi
            ;;
        restore) command python3 -ISB "$__dune_root/manage.py" restore ;;
        *) __dune_view "$@" ;;
    esac
}

# Leave an existing command or alias named dune (e.g. OCaml) accessible.
if ! type -t dune >/dev/null; then
    function dune { dune-ui "$@"; }
fi

__dune_prompt() {
    local rc=$? path=$PWD tail state branch dirty='' limit
    local cols=${COLUMNS:-40}
    if [[ $path == "$HOME" ]]; then path='~'
    elif [[ $path == "$HOME/"* ]]; then path="~/${path#"$HOME"/}"; fi
    path=${path//[[:cntrl:]]/?}
    limit=$((cols*2/5))
    ((limit<6)) && limit=6
    if (( ${#path} > limit )); then
        tail=${path##*/}
        if (( ${#tail}+2 <= limit )); then path="…/$tail"; else path="…${path:1-limit}"; fi
    fi
    __dune_here=$path
    __dune_ref=''
    if [[ -x $PREFIX/bin/git && $cols -ge 25 && ${DUNE_GIT:-1} != 0 ]]; then
        state=$(command timeout 0.35 git --no-optional-locks status -b --porcelain=v1 -uno --ignore-submodules=all 2>/dev/null) || state=''
        if [[ $state == '## '* ]]; then
            branch=${state%%$'\n'*}
            branch=${branch#'## '}
            branch=${branch#'No commits yet on '}
            branch=${branch#'Initial commit on '}
            branch=${branch%%...*}
            branch=${branch%%' ['*}
            [[ $branch == 'HEAD '* ]] && branch=detached
            branch=${branch//[[:cntrl:]]/?}
            limit=$((cols/4))
            (( ${#branch} > limit )) && branch="${branch:0:limit-1}…"
            [[ $state == *$'\n'* ]] && dirty='*'
            __dune_ref=" $branch$dirty"
        fi
    fi
    # Expand directory and ref as variables, never as shell source.
    PS1='\[\e[93m\]◒ \[\e[1;36m\]${__dune_here}\[\e[0;95m\]${__dune_ref}\[\e[0m\]'
    if ((rc)); then
        PS1+="\[\e[91m\] !$rc ›\[\e[0m\] "
    else
        PS1+='\[\e[93m\] ›\[\e[0m\] '
    fi
    PS2='\[\e[90m\]  … \[\e[0m\]'
}

__dune_key() {
    local before=$PWD
    dune-ui
    if [[ $before != "$PWD" ]]; then
        __dune_prompt
        printf '\r\e[2K'
    fi
}

if [[ ${DUNE_PROMPT:-1} != 0 ]]; then
    # Bash 5.1+ runs each PROMPT_COMMAND element before displaying the prompt.
    if [[ " ${PROMPT_COMMAND[*]-} " != *" __dune_prompt "* ]]; then
        PROMPT_COMMAND=( "${PROMPT_COMMAND[@]}" __dune_prompt )
    fi
fi
if [[ -t 0 ]]; then
    bind -x '"\e[24~":__dune_key'
    bind -x '"\C-x\C-o":__dune_key'
    bind 'set colored-stats on'
    bind 'set colored-completion-prefix on'
fi
if [[ -t 1 && -z ${DUNE_QUIET:-} && ${TERM:-dumb} != dumb && -z ${BASH_EXECUTION_STRING:-} ]]; then
    __dune_view welcome || :
fi
